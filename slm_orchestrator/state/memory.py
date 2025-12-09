import json
import redis.asyncio as redis # Use Async Client
from typing import List

class SessionManager:
    def __init__(self, config):
        self.client = redis.Redis(
            host=config['redis']['host'],
            port=config['redis']['port'],
            db=config['redis']['db'],
            decode_responses=True
        )
        self.ttl = config['redis']['ttl']

    async def add_message(self, session_id: str, role: str, content: str, domain: str = None):
        key = f"session:{session_id}"
        meta_key = f"session:{session_id}:meta"
        
        message = json.dumps({"role": role, "content": content})
        
        async with self.client.pipeline() as pipe:
            pipe.rpush(key, message)
            pipe.expire(key, self.ttl)
            # Store last active domain for Sticky Routing
            if domain:
                pipe.set(meta_key, domain, ex=self.ttl)
            await pipe.execute()

    async def get_history(self, session_id: str, limit: int = 5) -> List[str]:
        key = f"session:{session_id}"
        messages = await self.client.lrange(key, -limit, -1)
        return [f"{json.loads(m)['role'].capitalize()}: {json.loads(m)['content']}" for m in messages]

    async def get_last_domain(self, session_id: str) -> str:
        """Retrieves the domain of the previous turn for context sticking."""
        key = f"session:{session_id}:meta"
        return await self.client.get(key)