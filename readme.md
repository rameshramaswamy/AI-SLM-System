# Enterprise SLM Ecosystem

![Status](https://img.shields.io/badge/Status-Production%20Ready-green)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![GPU](https://img.shields.io/badge/GPU-NVIDIA%20A10%2B-red)
![License](https://img.shields.io/badge/License-MIT-grey)

A production-grade Enterprise AI platform designed to deploy, secure, and automate **Domain-Specific Small Language Models (SLMs)**.

Instead of a single massive model, this platform utilizes a **Multi-LoRA Architecture** to serve distinct experts (Accounting, Sales, Auditing) on a single GPU, reducing costs by 90% while maintaining high domain precision.

---

## 🏗️ Architecture

The platform is modularized into 6 distinct layers, designed for microservices deployment on Kubernetes.

```mermaid
graph TD
    User[Web UI / ERP] -->|HTTPS| Gate[Layer 4: Security Gate]

    subgraph "DMZ (Security)"
      Gate -->|WAF & Auth| PII[PII Redaction]
      Gate -->|RBAC| Limiter[Rate Limiter]
    end

    Gate -->|Clean Request| Orch[Layer 3: Orchestrator]

    subgraph "Application Logic"
      Orch -->|Intent| Router[Semantic Router]
      Orch -->|History| Redis[(Session Memory)]
    end

    Orch -->|Context| RAG[Layer 2: RAG Engine]
    Orch -->|Inference| Engine[Layer 2: Inference Engine]

    subgraph "The Engine Room"
      RAG -->|Hybrid Search| Qdrant[(Vector DB)]
      Engine -->|Base Model| GPU[LoRAX Server]
      GPU -->|Hot Swap| Adapter1[Sales LoRA]
      GPU -->|Hot Swap| Adapter2[Accounting LoRA]
    end

    User -->|Thumbs Down| MLOps[Layer 6: MLOps Pipeline]
    MLOps -->|Retrain| Factory[Layer 1: Model Factory]
    Factory -->|New Adapter| Registry[Model Registry]
    Registry -->|GitOps| GPU
```

---

## 🚀 Key Features

- **Multi-LoRA Serving:** dynamic loading of adapters (Sales, Audit, Tax) allows 4+ domains to run on a single 24GB GPU.
- **Hybrid RAG:** Combines Dense Vectors (Semantic) and Sparse Vectors (Keywords) + Cross-Encoder Reranking for high-precision retrieval.
- **Zero-Trust Security:** OIDC Authentication, RBAC, ML-based WAF, and Bi-directional PII Redaction.
- **Self-Improving:** Automated Feedback Loop (RLHF/DPO) that retrains models based on user "Thumbs Down" actions.
- **Observability:** Full ELK-ready JSON logging, drift detection, and data lineage tracking.

---

## 🛠️ Tech Stack

| Component          | Technology           | Purpose                                       |
| :----------------- | :------------------- | :-------------------------------------------- |
| **Model Training** | Unsloth, PyTorch     | 2x Faster fine-tuning, 60% less VRAM.         |
| **Inference**      | LoRAX (Predibase)    | Serving 100s of adapters on one GPU.          |
| **Orchestration**  | FastAPI, LangChain   | Managing state, routing, and tools.           |
| **Database**       | Qdrant, Redis        | Vector storage and caching.                   |
| **Security**       | Presidio, DeBERTa    | PII scrubbing and Prompt Injection detection. |
| **Frontend**       | Next.js, Tailwind    | Role-based dashboard.                         |
| **MLOps**          | MLflow, Helm, GitOps | Registry, Deployment, and Versioning.         |

---

## 📂 Project Structure

```bash
.
├── slm_factory/         # Phase 1: Data Prep & Training (The "Spine")
├── slm_engine/          # Phase 2: RAG & Inference (The "Engine")
├── slm_orchestrator/    # Phase 3: Routing & API (The "Brain")
├── slm_security_gate/   # Phase 4: WAF, Auth & PII (The "Shield")
├── slm_ui/              # Phase 5: Next.js Dashboard (The "Face")
└── slm_mlops/           # Phase 6: Automation & K8s (The "Lifecycle")
```

---

## ⚡ Quick Start Guide

### Prerequisites

- **OS:** Linux (Ubuntu 20.04+) or WSL2.
- **Hardware:** NVIDIA GPU (16GB+ VRAM recommended for training, 8GB for inference).
- **Tools:** Docker, Python 3.10+, Node.js 18+.

### Phase 1: Train the Models

Generate the "brains" of the system.

```bash
# 1. Setup Environment
cd slm_factory
python setup_project.py

# 2. Run Training Pipeline (Generates Adapters)
# Note: Requires GPU. Results saved to artifacts/adapters
python run_pipeline_v2.py
```

### Phase 2: Start the Engine (Inference & RAG)

Spin up the GPU server and Vector Database.

```bash
# 1. Start Docker Containers (Qdrant + LoRAX)
cd slm_engine/infrastructure
docker-compose up -d

# 2. Verify Inference
cd ../..
python slm_engine/test_engine_optimized.py
```

### Phase 3: Start the Orchestrator

The logic layer that routes queries to the correct adapter.

```bash
# Start FastAPI Service
python slm_orchestrator/api/main.py
# Runs on http://localhost:8000
```

### Phase 4: Secure the Platform

Start the Security Gateway (Proxy).

```bash
# Start Security Proxy
python slm_security_gate/api/main.py
# Runs on http://localhost:8081 (Exposes /secure/chat)
```

### Phase 5: Launch the UI

Start the user-facing dashboard.

```bash
cd slm_ui
npm install
npm run dev
# Open http://localhost:3000
```

---

## 🤖 MLOps Automation (Phase 6)

The platform includes a self-healing pipeline.

1.  **Feedback:** When users click "Thumbs Down" in the UI, logs are saved to `slm_factory/data/feedback`.
2.  **Trigger:** The MLOps pipeline scans this folder.
3.  **Run Pipeline:**
    ```bash
    python slm_mlops/run_optimized_mlops.py
    ```
    - Checks for Data Drift.
    - Retrains the specific adapter.
    - Runs "Champion vs Challenger" evaluation using LLM-as-a-Judge.
    - Updates Kubernetes Helm Charts via GitOps if the new model is better.

---

## 🔐 Configuration

### Environment Variables

Create a `.env` file in `slm_security_gate`:

```ini
AUTH_SECRET_KEY=super_secret_key_change_in_prod
PII_ENABLED=True
ML_WAF_ENABLED=True
ORCHESTRATOR_URL=http://localhost:8000
```

### Role-Based Access Control (RBAC)

Define policies in `slm_security_gate/configs/security_config.yaml`:

```yaml
rbac_policies:
  accounting: ["cfo", "accountant"]
  sales: ["sales_rep", "manager"]
  auditing: ["auditor"]
```

---

## 🤝 Contributing

1.  Fork the repository.
2.  Create a feature branch: `git checkout -b feature/new-adapter`.
3.  Commit changes: `git commit -m 'Add Legal Adapter'`.
4.  Push to branch: `git push origin feature/new-adapter`.
5.  Open a Pull Request.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
