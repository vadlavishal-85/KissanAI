# KisanAI

**A Multilingual, Image-Based and Evidence-Grounded Agricultural Advisory System**

| Field | Details |
| --- | --- |
| **Institution** | KLH University |
| **Department** | Artificial Intelligence and Data Science |
| **Domain** | Generative Artificial Intelligence |
| **Academic Year** | 2026–2027 |
| **Team Members** | Vadla Vishal (`2510080031`), Krishna Vamshi (`2510080034`) |
| **Project Guides** | Dr. Madhu Oruganti, Dr. Sandeep Reddy |
| **Repository** | https://github.com/vadlavishal-85/KissanAI |

---

## 1. Project Introduction

KisanAI is an academic Generative AI project aimed at helping farmers diagnose potential crop issues and obtain trustworthy, source-grounded agricultural guidance. By combining computer vision for leaf disease classification, Retrieval-Augmented Generation (RAG) over verified agricultural documents, and multilingual LLM interaction (Telugu, Hindi, and English), the system will provide accessible and explainable recommendations.

The initial image classification scope focuses on **tomato disease detection** using **EfficientNet-B0**.

> **Current status:** **Phase 4, Step 2B — Safety-Reviewed Production Evidence Collection Active.** EfficientNet-B0 inference (`POST /api/v1/predict`), RAG evidence retrieval (`POST /api/v1/retrieve`), and unified image-to-evidence analysis (`POST /api/v1/analyze`) are implemented. LLM advisory generation and frontend development are not yet implemented.

---

## 2. Project Objectives

- Allow farmers to upload crop or leaf images for preliminary disease screening.
- Enable natural-language agricultural questions in **Telugu**, **Hindi**, and **English**.
- Retrieve relevant context from trusted agricultural documents.
- Generate clear, evidence-grounded agricultural advisory responses.
- Display source references supporting each generated recommendation.
- Build a clean, modular, testable backend ready to integrate with ML, RAG, and frontend modules across phases.

---

## 3. Technology Stack

### Current (Phase 1 — Backend Foundation)
- **Language:** Python
- **API Framework:** FastAPI
- **ASGI Server:** Uvicorn (`uvicorn[standard]`)
- **Validation & Settings:** Pydantic, Pydantic Settings, `python-dotenv`, `python-multipart`
- **Data & Image Utilities:** NumPy, Pandas, Pillow, OpenCV (`opencv-python-headless`)
- **Testing:** `pytest`, `httpx`

### Planned (Future Phases)
- **Deep Learning & Vision:** PyTorch, EfficientNet-B0
- **Multilingual Embeddings & RAG:** Multilingual Sentence Transformers, ChromaDB
- **LLM Advisory Generation:** Google Gemini API (initial candidate)
- **Frontend:** React + Vite

---

## 4. Project Directory Structure

```text
KissanAI/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (e.g., health check)
│   │   ├── core/           # Pydantic Settings configuration
│   │   ├── models/         # Future ML / vision model wrappers
│   │   ├── schemas/        # Reusable Pydantic request/response schemas
│   │   ├── services/       # Future vision, RAG, and LLM services
│   │   ├── __init__.py
│   │   └── main.py         # FastAPI application entrypoint
│   ├── tests/
│   │   ├── __init__.py
│   │   └── test_health.py  # Pytest tests for Phase 1 endpoints
│   ├── .env.example        # Environment variable template (no real secrets)
│   └── requirements.txt    # Phase 1 backend dependencies
├── data/
│   ├── raw/                # Raw datasets (git-ignored)
│   ├── processed/          # Preprocessed datasets (git-ignored)
│   ├── documents/          # Trusted agricultural source documents (future)
│   └── evaluation/         # Evaluation datasets and benchmarks (future)
├── models/                 # Trained model weights (git-ignored)
├── notebooks/              # Experimentation notebooks (future)
├── reports/                # Project reports and evaluation summaries
├── scripts/                # Utility and preprocessing scripts (future)
├── .gitignore
└── README.md
```

---

## 5. Python Environment Setup

Create and activate a virtual environment named `.venv` inside the project root:

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
```

---

## 6. Dependency Installation

With `.venv` activated, install Phase 1 backend dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

Optionally, create a local environment file from the template (do **not** commit `.env`):

```powershell
Copy-Item backend/.env.example backend/.env
```

Environment variables supported in `backend/.env`:
- `APP_NAME` (default: `KisanAI`)
- `APP_ENV` (default: `development`)
- `DEBUG` (default: `true`)
- `API_PREFIX` (default: `/api`)
- `GEMINI_API_KEY` (placeholder only for future LLM phases)

---

## 7. Running the FastAPI Server

From the project root (with `.venv` activated):

```powershell
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Or from inside the `backend/` directory:

```powershell
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the running endpoints:
- **Root:** `http://127.0.0.1:8000/`
- **Health Check:** `http://127.0.0.1:8000/api/health`

Expected health-check response:
```json
{
  "status": "healthy",
  "application": "KisanAI",
  "version": "1.0.0"
}
```

### Running Tests

From inside the `backend/` directory (or with `PYTHONPATH=backend`):

```powershell
cd backend
pytest -v
```

---

## 8. Accessing Swagger Documentation

While the FastAPI server is running, open:
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **OpenAPI Schema:** `http://127.0.0.1:8000/openapi.json`

---

## 9. Current Development Phase

**Phase 4, Step 2B — Safety-Reviewed Production Evidence Collection**

### Production Evidence Collection & Safety Status

- **Active production ChromaDB collection:** `kisanai_tomato_kb_safe_v2` (**8** approved diagnostic and cultural-IPM chunks).
- **Retained non-production collections (audit & rollback investigation only — do NOT use for production retrieval):**
  - `kisanai_tomato_kb` (`128` records — original uncurated document index)
  - `kisanai_tomato_kb_curated_v1` (`18` records — superseded because 10 chunks contain historical/unverified/banned chemical recommendations)
- **Classifier classes vs evidence-supported classes:** EfficientNet-B0 continues to output all **10** official tomato classes (`0–9`). Production evidence retrieval currently supports **6** classes:
  - **Supported:** `{0, 1, 4, 5, 7, 8}` (Bacterial Spot, Early Blight, Septoria Leaf Spot, Two-Spotted Spider Mite, Tomato Yellow Leaf Curl Virus, Tomato Mosaic Virus)
  - **Temporarily unsupported (return `insufficient`):** `{2, 3, 6, 9}` (Late Blight — quarantined pending clean non-chemical evidence; Leaf Mold, Target Spot, and Healthy — no approved local evidence yet)
- **Coverage & safety limitations:** Retrieval coverage is intentionally limited to **8** clean chunks until additional verified, non-chemical/label-checked evidence is added. Deterministic content-safety filtering prevents known prohibited/restricted pesticides, antibiotics, and dosage patterns from entering `safe_v2`, but is **not** a substitute for human review, real-world diagnostic validation, or current Indian CIB&RC regulatory verification. No silent fallback to older collections is permitted if `kisanai_tomato_kb_safe_v2` is unavailable.
- **Pre-inference image-quality screening (Phase 4.5, Step 2):** Both `POST /api/v1/predict` and `POST /api/v1/analyze` now run deterministic OpenCV/NumPy checks (`backend/app/services/image_quality_service.py`) before EfficientNet-B0 inference and retrieval to reject blank/solid/near-uniform images, extreme under/overexposure, and severe blur (`HTTP 422`). Thresholds are **provisional** (calibrated on synthetic images only; zero real tomato field images exist in `data/`). This is **not** a tomato-vs-non-tomato image-domain classifier.

> **Historical note:** Phase 1 originally established the FastAPI backend foundation; Phases 2–3 added EfficientNet-B0 inference, the knowledge-base pipeline, multilingual E5 embeddings (`intfloat/multilingual-e5-small`), ChromaDB retrieval, and `POST /api/v1/analyze`. LLM advisory generation, BHASHINI/translation integration, React frontend, and cloud deployment remain upcoming.

---

## 10. Upcoming Development Phases

1. **Phase 2:** Tomato leaf dataset preparation, preprocessing pipeline, and EfficientNet-B0 disease classification baseline.
2. **Phase 3:** Image inference service and prediction API endpoints integrated into FastAPI.
3. **Phase 4:** Agricultural document ingestion, multilingual embeddings, and ChromaDB RAG retrieval pipeline.
4. **Phase 5:** Evidence-grounded LLM advisory generation (Gemini API candidate) with citation tracking and multilingual support (Telugu, Hindi, English).
5. **Phase 6:** React + Vite frontend integration and end-to-end user experience.
6. **Phase 7:** Evaluation, testing, documentation, and final deployment readiness.
