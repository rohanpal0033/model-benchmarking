# Computer Vision Model Benchmarking Platform

An end-to-end benchmarking and evaluation platform for computer vision models (Ball Tracking, Stump Detection, Pitch Detection) supporting **Model-vs-Model**, **Model-vs-Human**, and **Human-vs-Human (IAA/IRR)** workflows.

---

## 🚀 Quickstart with Docker (Recommended for Tech Lead / Reviewer)

The entire full-stack platform (PostgreSQL database, FastAPI backend, and Nginx-powered React frontend) runs in Docker on **Windows, Linux, or macOS**.

### Option A: Docker with NVIDIA GPU (Recommended on 16 GB NVIDIA Laptop / CUDA)
**Prerequisites on the NVIDIA machine:**
- **Windows:** Latest NVIDIA Driver installed on Windows + Docker Desktop using the **WSL 2 backend**.
- **Linux:** NVIDIA Driver + [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).

Start the platform with CUDA GPU acceleration:
```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d
```
Verify the container detects the GPU:
```bash
docker exec benchmarking-api python -c "import torch; print('CUDA available:', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```

### Option B: Docker Standard / CPU Mode (Mac or Non-NVIDIA Laptops)
*(Note: Docker Desktop on Windows cannot pass through integrated Intel UHD GPUs into Linux containers; use Terminal GPU Mode below for Intel DirectML acceleration on Windows.)*
```bash
docker compose up --build -d
```

### Open in Browser
- **Web Application**: [http://localhost:5173](http://localhost:5173)
- **FastAPI Interactive API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## ⚡ Terminal GPU CLI Mode (Works with NVIDIA CUDA & Windows Intel DirectML)

To run a complete benchmark over a folder containing `.pth` model(s), `.mp4` clips, and `.json` Ground Truth files and generate the **4-page Executive PDF + Excel + CSV** reports directly from the terminal:

```bash
python run_gpu_benchmark.py --folder "path/to/your/data_folder"
```
Outputs are saved to `gpu_benchmark_results/benchmark_report.pdf`, `benchmark_results.xlsx`, and `benchmark_results.csv`.
- **NVIDIA GPU (Windows/Linux):** Uses CUDA automatically (`BENCHMARK_DEVICE=auto`, chunk size 10).
- **Intel UHD / AMD GPU (Windows):** Install `torch-directml` (`pip install torch-directml`) and it automatically runs via DirectML within a safe < 4 GB memory footprint.

---

## 🛑 Stopping the Platform
```bash
docker compose down
```

---

## 📁 Architecture & Docker Services

| Container Name | Service | Tech Stack | Port Mapping | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **`benchmarking-frontend`** | Web Client | React 19, TypeScript, Vite, Nginx Alpine | `5173:80` | Production UI with Nginx reverse proxy (`/api/`) and 50 GB upload support |
| **`benchmarking-api`** | Backend Engine | FastAPI, PyTorch, OpenCV, FFmpeg, ReportLab | `8000:8000` | Automated model evaluation runner, metrics engine, and PDF/Excel report generator |
| **`benchmarking-postgres`** | Database | PostgreSQL 16 Alpine | `5433:5432` | Relational store for users, projects, tasks, models, and benchmark telemetry |

---

## 🔬 Core Benchmarking Capabilities

1. **Model-vs-Model Benchmark**:
   - Compares 2 or more candidate model checkpoints (`.pth`) against a frozen Ground Truth dataset.
   - Evaluates frame-indexed ball tracking accuracy: Precision, Recall, F1, and Pixel Center Error.
   - Evaluates cricket temporal events: **Release**, **Pitching**, and **Impact** within $\pm 1$, $\pm 2$, and $\pm 5$ frame thresholds.
   - Produces a comprehensive **4-page executive PDF benchmark report** + Excel + CSV data exports.
   - Evaluates against an automated **Production Quality Gate (e.g. 80%)** and designates the winner for the production prediction API.

2. **Resilient Execution**:
   - **Smart Resume**: Completed clip predictions are preserved; interrupted runs resume automatically without repeating completed clips.
   - **Memory Chunking**: Model spatial passes use chunked inferences with automatic cache clearance, ensuring steady ~86MB GPU/CPU memory footprint.
   - **Pluggable Services**: Built-in architecture ready for `ball_tracking`, `stump_detection`, and `pitch_detection`.

---

## 💻 Local Native Development (Without Docker)

### Backend (Python 3.11/3.12)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate.bat
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend (Node 18+)
```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```
