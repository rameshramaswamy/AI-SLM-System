import os
import yaml
from pathlib import Path

def generate_helm_chart(config):
    chart_dir = Path("slm_mlops/k8s/charts/slm-enterprise")
    templates_dir = chart_dir / "templates"
    templates_dir.mkdir(parents=True, exist_ok=True)

    # 1. Chart.yaml
    with open(chart_dir / "Chart.yaml", "w") as f:
        f.write("""apiVersion: v2
name: slm-enterprise
description: Enterprise SLM Platform with HPA
type: application
version: 0.1.0
appVersion: "1.0.0"
""")

    # 2. Values.yaml
    values = {
        "replicaCount": 1,
        "image": {
            "orchestrator": "slm-orchestrator:latest",
            "gate": "slm-gate:latest",
            "lorax": "ghcr.io/predibase/lorax:latest"
        },
        "resources": {
            "lorax": {
                "limits": {"nvidia.com/gpu": 1}
            }
        },
        "autoscaling": {
            "enabled": True,
            "minReplicas": 1,
            "maxReplicas": 5,
            "targetCPUUtilizationPercentage": 80
        }
    }
    with open(chart_dir / "values.yaml", "w") as f:
        yaml.dump(values, f)

    # 3. Deployment: Orchestrator
    with open(templates_dir / "orchestrator-deployment.yaml", "w") as f:
        f.write("""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}-orchestrator
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: orchestrator
  template:
    metadata:
      labels:
        app: orchestrator
    spec:
      containers:
        - name: orchestrator
          image: "{{ .Values.image.orchestrator }}"
          ports:
            - containerPort: 8000
          env:
            - name: ENGINE_URL
              value: "http://{{ .Release.Name }}-lorax"
""")

    # 4. Deployment: LoRAX (GPU)
    with open(templates_dir / "lorax-deployment.yaml", "w") as f:
        f.write("""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}-lorax
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lorax
  template:
    metadata:
      labels:
        app: lorax
    spec:
      containers:
        - name: lorax
          image: "{{ .Values.image.lorax }}"
          resources:
            limits:
              nvidia.com/gpu: {{ .Values.resources.lorax.limits.nvidia.com/gpu }}
          volumeMounts:
            - name: adapters
              mountPath: /data/adapters
      volumes:
        - name: adapters
          persistentVolumeClaim:
            claimName: model-adapters-pvc
""")

    # 5. HPA (Horizontal Pod Autoscaler)
    with open(templates_dir / "hpa.yaml", "w") as f:
        f.write("""apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ .Release.Name }}-orchestrator-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {{ .Release.Name }}-orchestrator
  minReplicas: {{ .Values.autoscaling.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.maxReplicas }}
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: {{ .Values.autoscaling.targetCPUUtilizationPercentage }}
""")

    print(f"✅ Helm Charts generated at {chart_dir}")

    # 6. CronJob: Weekly Retraining
    with open(templates_dir / "retraining-cronjob.yaml", "w") as f:
        f.write("""apiVersion: batch/v1
kind: CronJob
metadata:
  name: {{ .Release.Name }}-retrainer
spec:
  schedule: "0 0 * * 0" # Weekly on Sunday
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: retrainer
            image: "slm-mlops-worker:latest"
            command: ["python", "run_pipeline.py"]
            env:
            - name: MLFLOW_TRACKING_URI
              value: "{{ .Values.mlflow.uri }}"
            volumeMounts:
            - name: data
              mountPath: /data
          restartPolicy: OnFailure
          volumes:
          - name: data
            persistentVolumeClaim:
              claimName: feedback-pvc
""")
    
    print("   ➕ Added CronJob for automated retraining.")

if __name__ == "__main__":
    # Load config mock
    config = {} 
    generate_helm_chart(config)