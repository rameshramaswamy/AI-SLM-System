import yaml
from pathlib import Path

class GitOpsManager:
    def __init__(self, chart_path="slm_mlops/k8s/charts/slm-enterprise"):
        self.values_path = Path(chart_path) / "values.yaml"

    def update_model_version(self, domain: str, version: str):
        """
        Updates the Helm Values file with the new model version.
        """
        if not self.values_path.exists():
            print("   ⚠️  Helm values.yaml not found. Skipping GitOps update.")
            return

        with open(self.values_path, "r") as f:
            values = yaml.safe_load(f)

        # Update the specific domain's adapter version
        # Structure: models -> accounting -> version
        if "models" not in values:
            values["models"] = {}
        if domain not in values["models"]:
            values["models"][domain] = {}
            
        old_version = values["models"][domain].get("version", "none")
        values["models"][domain]["version"] = version
        
        with open(self.values_path, "w") as f:
            yaml.dump(values, f)
            
        print(f"   ☸️  GitOps: Updated values.yaml. {domain}: {old_version} -> {version}")
        print("       (ArgoCD will pick this up automatically)")