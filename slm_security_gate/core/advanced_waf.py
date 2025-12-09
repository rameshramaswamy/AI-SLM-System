import torch
from transformers import pipeline
from slm_security_gate.core.audit import AuditLogger
from slm_security_gate.configs.settings import get_settings

settings = get_settings()

class MLWAF:
    def __init__(self):
        self.enabled = settings.ML_WAF_ENABLED
        if self.enabled:
            print("🛡️  Loading ML Injection Detector (Deepset/deberta-v3)...")
            # Using a model specifically fine-tuned for prompt injection
            # In prod, download this into the docker image to avoid runtime download
            self.classifier = pipeline(
                "text-classification", 
                model="deepset/deberta-v3-base-injection", 
                tokenizer="deepset/deberta-v3-base-injection",
                device=-1 # CPU
            )

    def scan(self, query: str, user_id: str):
        if not self.enabled:
            return

        # Run inference
        result = self.classifier(query)[0]
        # Result format: {'label': 'INJECTION', 'score': 0.99}
        
        if result['label'] == 'INJECTION' and result['score'] > 0.90:
            AuditLogger.log_security_event("prompt_injection_blocked", user_id, f"Score: {result['score']:.2f}")
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Security Violation: Prompt Injection Detected")