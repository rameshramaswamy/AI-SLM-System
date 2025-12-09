from slm_security_gate.core.audit import AuditLogger

class UsageTracker:
    @staticmethod
    def log_usage(user_id: str, domain: str, response_payload: dict):
        """
        Extracts token counts (if available) or estimates them.
        Logs for billing.
        """
        # Assuming Phase 3/2 returns metadata about usage or we estimate by length
        # Approximate: 1 token ~= 4 chars
        
        answer = response_payload.get("answer", "")
        # Metadata from Phase 3 might contain 'usage' key if using OpenAI-compatible format
        # For now, we estimate based on length for cost allocation.
        est_tokens = len(answer) // 4
        
        AuditLogger.logger.info("billable_usage", 
                                user=user_id, 
                                domain=domain, 
                                est_tokens=est_tokens, 
                                cost_center="IT-AI-OPS")