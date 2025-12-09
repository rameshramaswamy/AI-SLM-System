import json
import hashlib
import redis
import httpx 
from typing import List, Generator, AsyncGenerator
from slm_engine.prompts.manager import PromptManager

class LoRAXClient:
    def __init__(self, config):
        self.base_url = config['engine']['lorax_url']
        self.prompt_mgr = PromptManager()
        self.cache = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
        self.cache_ttl = 3600
        # Re-use a single async client for connection pooling
        self.aclient = httpx.AsyncClient(timeout=60.0)

    def _get_cache_key(self, prompt: str, adapter_id: str) -> str:
        raw = f"{adapter_id}:{prompt}"
        return hashlib.sha256(raw.encode()).hexdigest()

    # OPTIMIZATION 3: Async Streaming
    async def generate_stream(self, prompt: str, adapter_id: str, context: List[str] = []) -> AsyncGenerator[str, None]:
        payload = self._build_payload(prompt, adapter_id, context, stream=True)
        
        try:
            async with self.aclient.stream("POST", f"{self.base_url}/generate_stream", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line:
                        decoded = line
                        if decoded.startswith("data:"):
                            data = json.loads(decoded[5:])
                            token = data.get("token", {}).get("text", "")
                            yield token
        except Exception as e:
            yield f"[Error: {str(e)}]"

    async def generate(self, prompt: str, adapter_id: str, context: List[str] = [], json_schema: dict = None) -> str:
        # 1. Cache Check
        cache_key = self._get_cache_key(prompt, adapter_id)
        # Note: redis-py is synchronous unless using redis.asyncio, keeping sync for simplicity here 
        # or assume wrapping in thread if strictly necessary. 
        # Ideally use `import redis.asyncio as redis` for full async.
        if self.cache.exists(cache_key):
             return f"{self.cache.get(cache_key)} (Cached)"

        # OPTIMIZATION 1: Use Template Engine
        full_prompt = self.prompt_mgr.render(
            "rag_chat.j2",
            domain=adapter_id.split('_')[0], # infer domain "sales" from "sales_lora"
            context=context,
            query=prompt,
            json_mode=(json_schema is not None),
            schema=json.dumps(json_schema, indent=2) if json_schema else ""
        )

        # OPTIMIZATION 2: Force Structured Output (Grammar)
        parameters = {
            "max_new_tokens": 512,
            "temperature": 0.1,
            "adapter_id": adapter_id
        }
        
        # LoRAX/vLLM specific constraint parameters
        # If the server supports 'response_format' (like OpenAI), use that. 
        # Otherwise, strict grammar injection in the prompt is often used for SLMs.
        # Here we assume the prompt does the heavy lifting, but we can pass 'grammar' if using LoRAX specialized client.
        
        payload = {
            "inputs": full_prompt,
            "parameters": parameters,
            "stream": False
        }

        # 2. Async Non-Blocking Call
        try:
            response = await self.aclient.post(f"{self.base_url}/generate", json=payload)
            response.raise_for_status()
            result = response.json()['generated_text']
            
            # 3. Cache
            self.cache.setex(cache_key, self.cache_ttl, result)
            return result
        except httpx.HTTPError as e:
            return f"Error: {str(e)}"

   
    async def close(self):
        await self.aclient.aclose()