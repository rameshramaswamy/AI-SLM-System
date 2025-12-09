import yaml
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from slm_security_gate.core.pii_handler import PIIGuard
from slm_security_gate.core.auth_manager import AuthManager
from slm_security_gate.core.audit import configure_audit_logging, AuditLogger
from slm_security_gate.core.waf import WAF
from slm_security_gate.core.limiter import TieredLimiter
from slm_security_gate.core.finops import UsageTracker  
from slm_security_gate.configs.settings import get_settings
from slm_security_gate.core.advanced_waf import MLWAF

settings = get_settings()
ml_waf = MLWAF()
configure_audit_logging()
waf = WAF()

# Load Config
def load_config():
    with open("slm_security_gate/configs/security_config.yaml", "r") as f:
        return yaml.safe_load(f)

config = load_config()
app = FastAPI(title="Enterprise Security Gate")

# Initialize Cores
pii_guard = PIIGuard(config)
auth_mgr = AuthManager(config)
orchestrator_url = config['proxy']['orchestrator_url']

class ChatRequest(BaseModel):
    session_id: str
    query: str
    target_domain: str = "general" # In Phase 3, Router decides domain, but Gate validates "intent" if known
                                   # or we validate generic access first.

async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")
    
    token = authorization.replace("Bearer ", "")
    user_data = auth_mgr.verify_token(token)
    return user_data

# Initialize
limiter = TieredLimiter(config)

@app.post("/secure/chat")
async def secure_chat_proxy(request: ChatRequest, req_info: Request, user: dict = Depends(get_current_user)):
    user_id = user.get("sub", "anon")
    user_roles = user.get("realm_access", {}).get("roles", [])
    ml_waf.scan(request.query, user_id)
    # 1. Tiered Rate Limiting (Business Logic)
    role_tier, limit = limiter.check_limit(user_id, user_roles)
    
    # 2. WAF & Input PII (Existing)
    waf.inspect(request.query, req_info.client.host)
    clean_query = pii_guard.sanitize(request.query, user_id=user_id)

    # 3. Pre-Routing RBAC (Existing)
    if not auth_mgr.check_access(user_roles, request.target_domain):
        raise HTTPException(status_code=403, detail="Access Denied")

    payload = {
        "session_id": request.session_id,
        "query": clean_query,
        "user_role": user_roles[0] if user_roles else "employee"
    }

    # 4. Forward to Orchestrator
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.post(f"{orchestrator_url}/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
            
            # 5. Post-Routing RBAC (Existing)
            actual_domain = data.get("metadata", {}).get("domain")
            if actual_domain and not auth_mgr.check_access(user_roles, actual_domain):
                raise HTTPException(status_code=403, detail="Unauthorized domain")

            # 6. OPTIMIZATION: Output DLP (Bi-Directional)
            # Ensure the model didn't leak PII
            safe_answer = pii_guard.redact_response(data['answer'], user_id)
            data['answer'] = safe_answer # Replace with safe text
            
            # 7. OPTIMIZATION: FinOps Logging
            UsageTracker.log_usage(user_id, actual_domain, data)

            return data

        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail="Orchestrator Error")

# Endpoint to revoke tokens (e.g., called by Identity Provider webhook)
@app.post("/secure/revoke")
async def revoke_token_endpoint(request: Request, user: dict = Depends(get_current_user)):
    # Only Admins can revoke
    roles = user.get("realm_access", {}).get("roles", [])
    if "admin" not in roles:
        raise HTTPException(status_code=403, detail="Admin only")
    
    data = await request.json()
    target_jti = data.get("jti")
    
    # Revoke
    auth_mgr.revoke_token(target_jti, expires_in=3600) # Revoke for 1 hour
    return {"status": "revoked", "jti": target_jti}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8081) # Runs on 8081, in front of 8000