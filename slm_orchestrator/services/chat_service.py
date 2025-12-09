import sys
import yaml
import asyncio
import time
from pathlib import Path

import json
from typing import AsyncGenerator
from slm_orchestrator.services.guardrail import SecurityGuard

sys.path.append(str(Path.cwd()))

from slm_engine.knowledge.vector_store import KnowledgeBase
from slm_engine.inference.lorax_client import LoRAXClient
from slm_orchestrator.router.classifier import SemanticRouter
from slm_orchestrator.state.memory import SessionManager
from slm_orchestrator.utils.logger import get_logger
from slm_orchestrator.services.feedback import FeedbackManager

log = get_logger("Orchestrator")

class OrchestratorService:
    def __init__(self, config):
        self.config = config
        self.guard = SecurityGuard()
        self.router = SemanticRouter(config)
        self.memory = SessionManager(config)
        
        # Load Engine Config
        with open(config['engine_config_path'], "r") as f:
            engine_cfg = yaml.safe_load(f)
            
        self.feedback_mgr = FeedbackManager()    
        self.kb = KnowledgeBase(engine_cfg)
        self.kb.init_cache() 
        self.llm = LoRAXClient(engine_cfg) # Ensure LoRAXClient is Async-compatible (Phase 2 update)

    async def handle_chat(self, session_id: str, query: str, user_role: str = "employee"):
        start_time = time.time()
        
        # PARALLEL STEP 1: Fetch Context & History
        # We need history to route effectively (Sticky Routing)
        history_task = self.memory.get_history(session_id)
        last_domain_task = self.memory.get_last_domain(session_id)
        
        history, last_domain = await asyncio.gather(history_task, last_domain_task)
        
        # STEP 2: Intelligent Routing
        domain = self.router.route(query, previous_domain=last_domain)
        adapter_id = f"{domain}_lora" if domain != "general" else None

        # PARALLEL STEP 3: RAG Retrieval & Memory Update
        # We can start searching Vector DB while simultaneously logging the user msg to Redis
        rag_task = self._fetch_context(domain, query, user_role)
        mem_update_task = self.memory.add_message(session_id, "user", query, domain)
        
        context, _ = await asyncio.gather(rag_task, mem_update_task)

        # STEP 4: Inference
        # Prepare Context Block
        full_context = [f"Chat History:\n" + "\n".join(history)] + context
        
        try:
            # Assuming LoRAXClient from Phase 2 has an async generate method
            # If strictly sync, wrap in asyncio.to_thread(self.llm.generate, ...)
            response = await self.llm.generate(query, adapter_id, full_context)
        except Exception as e:
            log.error("inference_failed", error=str(e))
            response = "I'm having trouble connecting to the cognitive engine. Please try again."

        # STEP 5: Async Cleanup
        # Save response to memory (Fire and forget, don't block return)
        asyncio.create_task(self.memory.add_message(session_id, "assistant", response, domain))

        latency = time.time() - start_time
        log.info("request_completed", session_id=session_id, domain=domain, latency=latency)

        return {
            "response": response,
            "meta": {
                "domain": domain,
                "adapter": adapter_id,
                "latency": round(latency, 3)
            }
        }

    async def _fetch_context(self, domain, query, role):
        if domain == "general": return []
        # Wrap blocking KB call if KB is not async
        return await asyncio.to_thread(self.kb.search, domain, query, user_role=role)
    
    async def handle_chat_stream(self, session_id: str, query: str, user_role: str) -> AsyncGenerator[str, None]:
        """
        Yields JSON strings: {"token": "..."} or {"meta": "..."}
        """
        
        # 1. SECURITY CHECK
        if not self.guard.scan(query):
            yield json.dumps({"error": "Request blocked by security policies."})
            return

        # 2. SEMANTIC CACHE CHECK
        cached_response = await asyncio.to_thread(self.kb.check_cache, query)
        if cached_response:
            log.info("cache_hit", session_id=session_id)
            yield json.dumps({"meta": {"source": "cache"}})
            yield json.dumps({"token": cached_response})
            # Update memory
            await self.memory.add_message(session_id, "user", query, "cache")
            await self.memory.add_message(session_id, "assistant", cached_response, "cache")
            return

        # 3. CONTEXT & ROUTING (Parallel)
        history_task = self.memory.get_history(session_id)
        last_domain_task = self.memory.get_last_domain(session_id)
        history, last_domain = await asyncio.gather(history_task, last_domain_task)

        domain = self.router.route(query, previous_domain=last_domain)
        adapter_id = f"{domain}_lora" if domain != "general" else None
        
        yield json.dumps({"meta": {"domain": domain, "adapter": adapter_id}})

        # 4. RAG Retrieval
        context = await self._fetch_context(domain, query, user_role)
        full_context = [f"History:\n" + "\n".join(history)] + context
        
        # Update Memory (User)
        await self.memory.add_message(session_id, "user", query, domain)

        # 5. STREAMING INFERENCE
        full_response = ""
        try:
            # Consume Phase 2 Stream
            # Note: We assume LoRAXClient.generate_stream is async (Phase 2 optimization)
            async for token in self.llm.generate_stream(query, adapter_id, full_context):
                full_response += token
                # Yield token to frontend
                yield json.dumps({"token": token})
                
        except Exception as e:
            log.error("stream_failed", error=str(e))
            yield json.dumps({"error": "Inference Interrupted"})

        # 6. ASYNC CLEANUP (Cache & Memory)
        # We assume response was successful if we have length
        if len(full_response) > 10:
            await self.memory.add_message(session_id, "assistant", full_response, domain)
            # Add to Cache for future
            asyncio.create_task(asyncio.to_thread(self.kb.add_to_cache, query, full_response))