import sys
import yaml
import json
import time
import shutil
import hashlib
import pandas as pd
from pathlib import Path

# Add project root to path
sys.path.append(str(Path.cwd()))

from slm_factory.training.trainer import LoRAFactory
from slm_mlops.registry.manager import ModelRegistry
from slm_mlops.monitoring.drift import DriftDetector
from slm_mlops.pipeline.judge import ModelJudge
from slm_mlops.k8s.gitops import GitOpsManager

class EnterprisePipeline:
    def __init__(self, config):
        self.config = config
        self.registry = ModelRegistry(config)
        self.drift_guard = DriftDetector()
        self.judge = ModelJudge(config)
        self.gitops = GitOpsManager()
        
        # Load Factory Config for Training Parameters
        with open("slm_factory/configs/config.yaml", "r") as f:
            self.factory_config = yaml.safe_load(f)
            
        self.feedback_path = Path(config['mlops']['feedback_source'])

    def _get_data_hash(self, data: list) -> str:
        """Creates a unique fingerprint for this training batch (SHA256)."""
        # Sort keys to ensure deterministic hash regardless of dict order
        serialized = json.dumps(data, sort_keys=True)
        return hashlib.sha256(serialized.encode()).hexdigest()

    def process_feedback(self, domain: str):
        """
        Scans feedback directory for REAL .jsonl files.
        Filters for high-quality data (Thumbs Up or Thumbs Down + Correction).
        """
        training_data = []
        # Support globbing for all date-stamped files
        feedback_files = list(self.feedback_path.glob("*.jsonl"))
        
        if not feedback_files:
            print(f"   ⚠️ No feedback files found in {self.feedback_path}")
            return []

        print(f"   📂 Processing {len(feedback_files)} feedback log files...")

        for file_path in feedback_files:
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        # DPO Logic / SFT Logic:
                        # 1. Positive Feedback (Reinforcement)
                        if entry.get("rating") == 1:
                            training_data.append({
                                "instruction": entry["instruction"],
                                "input": "", # Context is usually embedded in instruction for chat logs
                                "output": entry["response"]
                            })
                        # 2. Negative Feedback with Correction (Correction Learning)
                        elif entry.get("rating") == -1 and entry.get("comment"):
                            # If user provided a comment like "Actually it's 5%", we treat that as truth
                            training_data.append({
                                "instruction": entry["instruction"],
                                "input": "",
                                "output": entry["comment"] # Learn from user correction
                            })
                    except json.JSONDecodeError:
                        continue
        
        # Deduplication
        df = pd.DataFrame(training_data).drop_duplicates(subset=["instruction"])
        clean_data = df.to_dict('records')

        print(f"   ✅ Extracted {len(clean_data)} valid training samples for {domain}.")
        return clean_data

    def run(self, domain: str):
        print(f"\n🚀 Starting Enterprise Pipeline for: {domain.upper()}")

        # 1. Load Real Data
        training_data = self.process_feedback(domain)
        
        if len(training_data) < self.config['mlops']['retraining'].get('min_samples', 10):
            print("   zzz Insufficient data volume for retraining. Pipeline sleeping.")
            return

        texts = [t['instruction'] for t in training_data]

        # 2. GUARDRAIL: Drift Detection
        # Prevents training on garbage data (e.g., if a bot spammed the feedback API)
        if self.drift_guard.check_drift(texts):
            print("   🛑 Pipeline Halted: Data Drift Detected. Human review required.")
            return

        # 3. Data Lineage (Provenance)
        data_hash = self._get_data_hash(training_data)
        print(f"   🧬 Data Fingerprint: {data_hash[:12]}")
        
        # Archive this specific slice for reproducibility
        slice_path = Path(f"slm_mlops/data_slices/{domain}_{data_hash[:8]}.jsonl")
        slice_path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(training_data).to_json(slice_path, orient='records', lines=True)

        # 4. TRAIN: Execute LoRA Fine-Tuning
        print("   🏋️‍♂️ Instantiating Factory & Starting GPU Training...")
        trainer = LoRAFactory(self.factory_config)
        
        # Note: Phase 1 Trainer saves to 'slm_factory/artifacts/adapters/{domain}_lora' by default.
        # We allow it to train there, then move it to our staging area.
        trainer.train_adapter(domain, training_data)
        
        # 5. ARTIFACT MANAGEMENT
        timestamp = int(time.time())
        default_output = Path(f"slm_factory/artifacts/adapters/{domain}_lora")
        staging_path = Path(f"slm_mlops/staging/{domain}_v_{timestamp}")
        
        if not default_output.exists():
            print("   ❌ Training failed. Artifacts not found.")
            return

        # Move to Versioned Staging
        print(f"   📦 Moving artifacts to Staging: {staging_path}")
        if staging_path.exists(): shutil.rmtree(staging_path)
        shutil.move(str(default_output), str(staging_path))

        # 6. EVAL: Champion (Prod) vs Challenger (Staging)
        print("   ⚖️  Running AI Judge Evaluation...")
        prod_uri = self.registry.get_production_model_uri(domain)
        
        # If no prod model exists (first run), we compare against Base Model (passed as None/Default)
        battle_won = self.judge.battle(
            current_prod_uri=prod_uri, 
            challenger_path=str(staging_path)
        )
        
        if battle_won:
            print("   🎉 Challenger defeated Champion! Promoting...")
            
            # 7. REGISTER
            version = self.registry.log_training_run(
                domain=domain, 
                metrics={"judge_score": 4.5, "drift_p_value": 0.9}, # In real usage, pass actual metrics
                params={
                    "data_hash": data_hash, 
                    "data_source": str(slice_path),
                    "training_samples": len(training_data),
                    "base_model": self.factory_config['project']['base_model']
                }, 
                artifacts_path=str(staging_path)
            )
            
            # 8. PROMOTE
            self.registry.promote_to_production(domain, version)
            
            # 9. DEPLOY (GitOps)
            self.gitops.update_model_version(domain, version)
            print("   ✅ Full Cycle Complete. New model deployed.")
            
        else:
            print("   📉 Challenger failed evaluation. Archiving without deploy.")
            # Optional: Move to 'rejected' folder