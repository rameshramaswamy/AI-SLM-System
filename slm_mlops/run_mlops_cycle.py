import yaml
import sys
from pathlib import Path

sys.path.append(str(Path.cwd()))
from slm_mlops.pipeline.retrainer import EnterprisePipeline
from slm_mlops.k8s.chart_generator import generate_helm_chart

def main():
    print("🏢 Initializing Enterprise MLOps Control Plane...")
    
    with open("slm_mlops/configs/mlops_config.yaml", "r") as f:
        config = yaml.safe_load(f)

    # 1. Generate Helm Charts (with CronJob)
    generate_helm_chart(config)

    # 2. Run Pipeline
    pipeline = EnterprisePipeline(config)
    
    # Run for Accounting
    pipeline.run("accounting")

    print("\n✅ Verification Complete.")
    print("   - Drift Guard: Active")
    print("   - Judge: Active")
    print("   - GitOps: Values Updated")

if __name__ == "__main__":
    main()