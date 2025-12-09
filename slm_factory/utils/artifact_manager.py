import os
import json
import shutil
import datetime
from pathlib import Path

class ArtifactManager:
    def __init__(self, config):
        self.local_repo = Path(config['paths']['adapters'])
        self.s3_bucket = config.get('remote', {}).get('s3_bucket', 'enterprise-slm-models')
    
    def get_next_version(self, domain: str) -> str:
        """Determines next version v1.0 -> v1.1 based on existing folders."""
        domain_path = self.local_repo / domain
        if not domain_path.exists():
            return "v1.0.0"
        
        versions = [d.name for d in domain_path.iterdir() if d.is_dir()]
        if not versions:
            return "v1.0.0"
        
        # Simple increment logic
        last_ver = sorted(versions)[-1] # v1.0.0
        major, minor, patch = map(int, last_ver.replace('v', '').split('.'))
        return f"v{major}.{minor + 1}.{patch}"

    def save_metadata(self, path: Path, domain: str, version: str, metrics: dict):
        """Saves a model card JSON alongside the weights."""
        metadata = {
            "model_id": f"{domain}-{version}",
            "domain": domain,
            "created_at": datetime.datetime.now().isoformat(),
            "base_model": "Llama-3-8B", # dynamic from config ideally
            "metrics": metrics,
            "status": "production_ready"
        }
        
        with open(path / "model_card.json", "w") as f:
            json.dump(metadata, f, indent=4)
            
    def upload_to_cloud(self, local_path: Path, domain: str, version: str):
        """Simulates upload to AWS S3 or HuggingFace Hub."""
        s3_key = f"s3://{self.s3_bucket}/{domain}/{version}/"
        print(f"☁️  [MOCK] Uploading {local_path} -> {s3_key}")
        # In production: boto3.client('s3').upload_file(...)
        return s3_key