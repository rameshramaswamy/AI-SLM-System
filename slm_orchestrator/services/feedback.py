import json
import time
import os
from pathlib import Path
from slm_orchestrator.utils.logger import get_logger

log = get_logger("Feedback")

class FeedbackManager:
    def __init__(self, storage_path="slm_factory/data/feedback"):
        # We store feedback where the Training Layer (Phase 1) can see it
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.current_file = self.path / f"dpo_dataset_{time.strftime('%Y%m%d')}.jsonl"

    async def save_feedback(self, session_id: str, query: str, response: str, rating: int, comment: str = None):
        """
        Saves interaction for DPO (Direct Preference Optimization).
        rating: 1 (Thumbs Up) or -1 (Thumbs Down)
        """
        entry = {
            "timestamp": time.time(),
            "session_id": session_id,
            "instruction": query,
            "response": response,
            "rating": rating, # 1 = Chosen, -1 = Rejected
            "comment": comment,
            "status": "pending_review" # For human reviewer
        }
        
        # Append to JSONL file (Atomic append is safe enough for this scale)
        with open(self.current_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
            
        log.info("feedback_recorded", session_id=session_id, rating=rating)
        
        