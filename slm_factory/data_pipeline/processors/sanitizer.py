import re
import hashlib

class DataSanitizer:
    """
    Enterprise Guardrails for Training Data.
    1. Removes PII (Emails, Phone Numbers, SSN-like patterns).
    2. Checks for duplicates using SHA256 hashing.
    """
    def __init__(self):
        # Regex patterns for common PII
        self.patterns = {
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b': '<EMAIL_REDACTED>',
            r'\b\d{3}-\d{2}-\d{4}\b': '<SSN_REDACTED>', # Simple US SSN
            r'\b\+?1?\d{9,15}\b': '<PHONE_REDACTED>',
            r'\b\d{16}\b': '<CC_REDACTED>' # Credit Card
        }
        self.seen_hashes = set()

    def clean_pii(self, text: str) -> str:
        for pattern, replacement in self.patterns.items():
            text = re.sub(pattern, replacement, text)
        return text

    def is_duplicate(self, text: str) -> bool:
        """Returns True if this exact text chunk has been seen before."""
        # Normalize text (remove whitespace noise)
        normalized = re.sub(r'\s+', ' ', text).strip().lower()
        content_hash = hashlib.sha256(normalized.encode('utf-8')).hexdigest()
        
        if content_hash in self.seen_hashes:
            return True
        self.seen_hashes.add(content_hash)
        return False