import re
from fastapi import HTTPException
from slm_security_gate.core.audit import AuditLogger

class WAF:
    def __init__(self):
        # Basic patterns for SQLi and XSS
        self.blocklist = [
            r"(?i)(union\s+select|select\s+.*\s+from|drop\s+table)", # SQLi
            r"(?i)(<script>|javascript:|onerror=)", # XSS
            r"(?i)(\.\./\.\./)" # Path Traversal
        ]

    def inspect(self, payload: str, ip: str):
        for pattern in self.blocklist:
            if re.search(pattern, payload):
                AuditLogger.log_security_event("waf_block", ip, f"Matched: {pattern}")
                raise HTTPException(status_code=400, detail="Security Policy Violation: Malicious Input Detected")