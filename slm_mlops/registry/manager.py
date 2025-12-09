import mlflow
from mlflow.tracking import MlflowClient

class ModelRegistry:
    def __init__(self, config):
        self.tracking_uri = config['mlops']['tracking_uri']
        mlflow.set_tracking_uri(self.tracking_uri)
        self.client = MlflowClient()
        self.experiment_name = config['mlops']['experiment_name']
        
        # Ensure experiment exists
        if not mlflow.get_experiment_by_name(self.experiment_name):
            mlflow.create_experiment(self.experiment_name)
        mlflow.set_experiment(self.experiment_name)

    def log_training_run(self, domain: str, metrics: dict, params: dict, artifacts_path: str):
        """Logs a retraining run and registers the model."""
        run_name = f"{domain}_retrain_{mlflow.utils.time_utils.get_current_time_millis()}"
        
        with mlflow.start_run(run_name=run_name) as run:
            # 1. Log Hyperparams
            mlflow.log_params(params)
            
            # 2. Log Metrics (Loss, Eval Score)
            mlflow.log_metrics(metrics)
            
            # 3. Log Artifacts (The Adapter Files)
            # In real usage, we upload the .safetensors to MLflow/S3
            mlflow.log_artifacts(artifacts_path, artifact_path="adapter")
            
            # 4. Register Model Version
            model_uri = f"runs:/{run.info.run_id}/adapter"
            registered_model = mlflow.register_model(model_uri, f"SLM_{domain}")
            
            return registered_model.version

    def promote_to_production(self, domain: str, version: str):
        """Transitions a specific version to Production stage."""
        name = f"SLM_{domain}"
        self.client.transition_model_version_stage(
            name=name,
            version=version,
            stage="Production",
            archive_existing_versions=True
        )
        print(f"🚀 Promoted {name} v{version} to Production.")

    def get_production_model_uri(self, domain: str):
        """Fetches the location of the current production model."""
        name = f"SLM_{domain}"
        models = self.client.get_latest_versions(name, stages=["Production"])
        if not models:
            return None
        return models[0].source