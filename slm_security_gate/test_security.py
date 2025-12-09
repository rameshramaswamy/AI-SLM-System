import requests
import sys
import time
from pathlib import Path

sys.path.append(str(Path.cwd()))
from slm_security_gate.core.auth_manager import AuthManager

def test_optimized_features():
    print("🚀 Testing Optimized Security Gate...")
    BASE_URL = "http://localhost:8081"
    
    # Mock Config for Token Gen
    mock_config = {'security': {'auth': {'secret_key': 'CHANGE_ME_IN_PROD', 'algorithm': 'HS256'}, 'rbac_policies': {}}}
    auth = AuthManager(mock_config)

    # 1. Test Tiered Rate Limiting
    print("\n1️⃣  Testing Rate Limits (Intern vs Admin)...")
    
    # Create Intern Token
    token_intern = auth.create_mock_token("intern_bob", ["default"])
    headers_intern = {"Authorization": f"Bearer {token_intern}"}
    
    # Hit limit (Default is 10)
    print("   Spamming as Intern...")
    for i in range(12):
        try:
            res = requests.post(f"{BASE_URL}/secure/chat", 
                              json={"session_id": "spam", "query": "hi", "target_domain": "general"},
                              headers=headers_intern)
            if res.status_code == 429:
                print(f"   ✅ Intern Blocked at request {i+1} (Correct)")
                break
        except: pass
    
    # Admin should still pass
    token_admin = auth.create_mock_token("admin_alice", ["admin"])
    headers_admin = {"Authorization": f"Bearer {token_admin}"}
    res = requests.post(f"{BASE_URL}/secure/chat", 
                        json={"session_id": "admin", "query": "hi", "target_domain": "general"},
                        headers=headers_admin)
    if res.status_code == 200:
        print("   ✅ Admin Request Passed (Higher Tier)")

    # 2. Test Output DLP
    # Note: To test this effectively, we need the Orchestrator to return PII.
    # Since Orchestrator is a black box here, we verify that the PIIGuard logic works unit-test style
    # or rely on the integration logs showing "dlp_leak_prevented" if we could force the model to leak.
    print("\n2️⃣  Verifying DLP Logic...")
    from slm_security_gate.core.pii_handler import PIIGuard
    # Use config from file
    import yaml
    with open("slm_security_gate/configs/security_config.yaml") as f:
        conf = yaml.safe_load(f)
    
    guard = PIIGuard(conf)
    leaky_response = "Here is the client phone number: 555-0199."
    cleaned = guard.redact_response(leaky_response, "test_user")
    
    if "<PHONE_NUMBER_REDACTED>" in cleaned:
        print(f"   ✅ Output DLP Working: {cleaned}")
    else:
        print("   ❌ Output DLP Failed.")

if __name__ == "__main__":
    test_optimized_features()