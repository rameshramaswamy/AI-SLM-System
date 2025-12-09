import structlog
import logging
import sys
from datetime import datetime

def configure_audit_logging():
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer() # Machine-readable logs
        ],
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

logger = structlog.get_logger()

class AuditLogger:
    @staticmethod
    def log_access(user_id, role, path, decision):
        """Log access control decisions."""
        logger.info("access_control", 
                    user=user_id, 
                    role=role, 
                    path=path, 
                    decision=decision,
                    timestamp=datetime.utcnow().isoformat())

    @staticmethod
    def log_pii_action(user_id, entity_type):
        """Log that PII was seen and redacted (never log the value)."""
        logger.warning("pii_redacted", 
                       user=user_id, 
                       entity_type=entity_type,
                       action="redact")

    @staticmethod
    def log_security_event(event_type, source_ip, detail):
        """Log potential attacks."""
        logger.critical("security_alert", 
                        event=event_type, 
                        ip=source_ip, 
                        detail=detail)