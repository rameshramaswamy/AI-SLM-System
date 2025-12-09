import redis
import time
from fastapi import HTTPException
from slm_security_gate.core.audit import AuditLogger

class TieredLimiter:
    def __init__(self, config):
        # Redis connection
        self.redis = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
        
        # Business Logic: Limits per Minute
        self.tiers = {
            "default": 10,       # Interns/Guests
            "employee": 50,      # Standard Staff
            "manager": 200,      # Managers
            "admin": 1000,       # System Admins/CFO
            "service_account": 5000 
        }

    def check_limit(self, user_id: str, roles: list):
        """
        Determines the highest tier for the user and checks usage.
        """
        # 1. Determine Max Limit based on Roles
        limit = self.tiers["default"]
        effective_role = "default"
        
        for role in roles:
            role_limit = self.tiers.get(role, 0)
            if role_limit > limit:
                limit = role_limit
                effective_role = role

        # 2. Redis Token Bucket (Simple Window)
        # Key: rate_limit:user_123
        key = f"rate_limit:{user_id}"
        
        current = self.redis.get(key)
        
        if not current:
            # First request, set expiry
            self.redis.setex(key, 60, 1)
        else:
            if int(current) >= limit:
                AuditLogger.log_security_event("rate_limit_exceeded", user_id, f"Role: {effective_role}, Limit: {limit}")
                raise HTTPException(
                    status_code=429, 
                    detail=f"Rate limit exceeded. Your tier ({effective_role}) allows {limit} req/min."
                )
            self.redis.incr(key)
            
        return effective_role, limit