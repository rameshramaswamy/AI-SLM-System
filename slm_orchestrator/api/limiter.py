import time
import redis
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from slm_orchestrator.utils.logger import get_logger

log = get_logger("RateLimiter")

class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, config):
        super().__init__(app)
        self.client = redis.Redis(
            host=config['redis']['host'],
            port=config['redis']['port'],
            db=config['redis']['db'],
            decode_responses=True
        )
        self.limit = 20 # Requests per minute
        self.window = 60 

    async def dispatch(self, request: Request, call_next):
        # Identify user (IP or Header)
        user_id = request.headers.get("X-User-ID", request.client.host)
        key = f"rate_limit:{user_id}"
        
        # Simple Counter Strategy
        current = self.client.incr(key)
        if current == 1:
            self.client.expire(key, self.window)
            
        if current > self.limit:
            log.warning("rate_limit_exceeded", user=user_id, count=current)
            raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again in 1 minute.")
            
        response = await call_next(request)
        
        # Add headers telling user their status
        response.headers["X-RateLimit-Limit"] = str(self.limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self.limit - current))
        
        return response