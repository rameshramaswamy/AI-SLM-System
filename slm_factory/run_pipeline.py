import sys
import os
import yaml
from pathlib import Path

sys.path.append(str(Path.cwd()))

from slm_factory.data_pipeline.processors.ingestor import PDFIngestor, TextIngestor
from slm_factory.data_pipeline.generator import SyntheticDataGenerator
from slm_factory.training.trainer import LoRAFactory
from slm_factory.evaluation.evaluator import ModelEvaluator
from slm_factory.utils.artifact_manager import ArtifactManager

def load_config():
    with open("slm_factory/configs/config.yaml", "r") as f:
        return yaml.safe_load(f)

def get_data(domain, config):
    """Tries to load real data, falls back to synthetic."""
    raw_path = Path(config['paths']['raw_data']) / domain
    
    # 1. Try PDF Ingestion
    if raw_path.exists() and list(raw_path.glob("*.pdf")):
        print(f"   📂 Found raw data for {domain}. Ingesting...")
        return PDFIngestor().process(str(raw_path))
    
    # 2. Fallback
    print(f"   ⚠️ No raw files found in {raw_path}. Using Synthetic Data Generator.")
    return SyntheticDataGenerator(domain).process()

def main():
    config = load_config()
    artifact_mgr = ArtifactManager(config)
    trainer = LoRAFactory(config)
    evaluator = ModelEvaluator(config)

    print("🚀 Initializing Enterprise SLM Production Pipeline...")

    for domain in config['project']['domains']:
        print(f"\n{'='*50}")
        print(f"DOMAIN: {domain.upper()}")
        print(f"{'='*50}")

        # 1. Versioning
        version = artifact_mgr.get_next_version(domain)
        print(f"📌 Target Version: {version}")

        # 2. Data
        data = get_data(domain, config)
        if not data: 
            print("   ❌ No data available. Skipping.")
            continue

        # 3. Train
        # We override the output dir in the trainer to support versioning
        adapter_save_path = Path(config['paths']['adapters']) / domain / version
        # (Note: You would update the trainer.py to accept a custom output_dir, 
        # or we move the files after training. For this snippet, let's assume trainer saves to default
        # and we move it.)
        
        # Train (Simplified call)
        trainer.train_adapter(domain, data) 
        
        # Move logic (since trainer saves to generic folder in previous iteration)
        default_output = Path(config['paths']['adapters']) / f"{domain}_lora"
        if default_output.exists():
             if adapter_save_path.exists(): shutil.rmtree(adapter_save_path)
             shutil.move(str(default_output), str(adapter_save_path))

        # 4. Evaluate with Ground Truth
        print("🔍 Validating Model...")
        # Add 'expected_output' to your test queries for scoring
        test_q = [{
            "instruction": f"Explain the core concept of {domain}.", 
            "input": "",
            "expected_output": f"{domain} involves tracking financial transactions or persuading customers." # Dummy ground truth
        }]
        
        results, avg_score = evaluator.evaluate(domain, test_q)
        
        # 5. Quality Gate
        status = "passed" if avg_score > 0.6 else "failed" # Quality Threshold
        print(f"   🎯 Quality Gate: {status.upper()} (Score: {avg_score})")
        
        metrics = {
            "avg_similarity_score": avg_score,
            "status": status
        }
        
        # 6. Publish
        if status == "passed":
            print("📦 Packaging Artifacts...")
            artifact_mgr.save_metadata(adapter_save_path, domain, version, metrics=metrics)
            # ... upload logic ...
        else:
            print("🛑 Model failed quality gate. Not publishing.")

if __name__ == "__main__":
    import shutil # import missing in main scope
    main()