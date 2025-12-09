import re
from slm_orchestrator.utils.logger import get_logger

log = get_logger("Guardrail")

class SecurityGuard:
    def __init__(self):
        # Regex for common Jailbreak patterns
        self.blocklist = [
            r"ignore previous instructions",
            r"system prompt",
            r"delete all files",
            r"drop table",
            r"you are now DAN",
            r"do anything now"
        ]

    def scan(self, query: str) -> bool:
        """
        Returns True if safe, False if malicious.
        """
        # 1. Length Check (Prevent DoS)
        if len(query) > 2000:
            log.warning("security_alert", reason="length_limit", length=len(query))
            return False

        # 2. Pattern Matching
        normalized = query.lower()
        for pattern in self.blocklist:
            if re.search(pattern, normalized):
                log.critical("security_alert", reason="jailbreak_attempt", pattern=pattern)
                return False
        
        return True