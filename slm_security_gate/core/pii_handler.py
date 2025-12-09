import logging

from presidio_anonymizer.entities import OperatorConfig
from slm_security_gate.core.audit import AuditLogger
from fastapi import HTTPException
logger = logging.getLogger("PIIGuard")

class PIIGuard:
    def __init__(self, config):
        self.enabled = config['security']['pii_enabled']
        self.entities = config['security']['pii_entities']
        if self.enabled:
            from presidio_analyzer import AnalyzerEngine
            from presidio_anonymizer import AnonymizerEngine
            # OPTIMIZATION: Load English model once to prevent reload latency
            self.analyzer = AnalyzerEngine()
            self.anonymizer = AnonymizerEngine()

    def sanitize(self, text: str, user_id: str) -> str:
        """Input Sanitization"""
        return self._process(text, user_id, "input")

    def redact_response(self, text: str, user_id: str) -> str:
        """Output DLP: Ensures no PII leaks back to user."""
        return self._process(text, user_id, "output")

    def _process(self, text: str, user_id: str, direction: str) -> str:
        if not self.enabled or not text:
            return text

        results = self.analyzer.analyze(text=text, entities=self.entities, language='en')
        
        if not results:
            return text

        # Log findings
        for res in results:
            AuditLogger.log_pii_action(user_id, res.entity_type)
            # CRITICAL: If we find PII in OUTPUT, it's a system failure/leak. Log as High Severity.
            if direction == "output":
                AuditLogger.log_security_event("dlp_leak_prevented", user_id, f"Blocked {res.entity_type} in response")

        # Anonymize
        from presidio_anonymizer.entities import OperatorConfig
        operators = {
            entity: OperatorConfig("replace", {"new_value": f"<{entity}_REDACTED>"})
            for entity in self.entities
        }
        
        return self.anonymizer.anonymize(
            text=text, analyzer_results=results, operators=operators
        ).text