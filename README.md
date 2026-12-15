# Computer Vision Model Benchmarking Platform

An end-to-end benchmarking and evaluation platform for computer vision models (**Ball Tracking**, **Stump Detection**, **Pitch Detection**) supporting **Model-vs-Model**, **Model-vs-Human**, and **Human-vs-Human (IAA/IRR)** workflows.

---

## 1. Prerequisites (One-Time Setup)

1. **Git:** Install [Git for Windows](https://git-scm.com/downloads/win) (or `xcode-select --install` on macOS).
2. **NVIDIA Driver *(NVIDIA GPU machines only)*:**
   - **Windows:** Install the latest NVIDIA GeForce / Studio Driver and reboot if prompted.
   - **Linux:** Install the NVIDIA Driver, Docker Engine, and the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
3. **WSL 2 *(Windows only)*:** Run in PowerShell (Administrator):
   ```powershell
   wsl --update
   ```
4. **Docker Desktop *(Windows / macOS)*:**
   - Install [Docker Desktop](https://www.docker.com/products/docker-desktop/).
   - On Windows, open **Docker Desktop -> Settings -> General**, verify **"Use the WSL 2 based engine"** is enabled, and wait until it shows **Engine running**.
5. **Verify GPU Passthrough *(NVIDIA GPU machines only)*:**
   ```powershell
   docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
   ```

---

## 2. Clone the Repository

```bash
git clone https://github.com/rohanpal0033/model-benchmarking.git
cd model-benchmarking
```
*(No manual Python or Node installation is required for Docker—dependencies are built automatically inside the containers.)*

---

## 3. Build & Start with Docker

With `BENCHMARK_DEVICE=auto`, the inference runner searches for a GPU first (`cuda` -> `xpu` -> `mps` -> DirectML) and automatically falls back to `cpu` if no GPU is available.

### Option A: NVIDIA GPU Laptop / Server (CUDA 12.4)
```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d
```

### Option B: Mac or Standard Windows Laptop (CPU Mode in Docker)
*(Note: Docker Desktop on Windows does not pass integrated Intel UHD GPUs into Linux containers. For Intel UHD GPU acceleration on Windows, see Section 6 below.)*
```bash
docker compose up --build -d
```

### Verify Containers & Device Detection
```bash
# 1. Confirm all 3 containers (frontend, api, postgres) are running
docker ps

# 2. Confirm backend health
curl http://localhost:8000/health

# 3. Confirm GPU/CPU selection ('cuda' on NVIDIA laptop, 'cpu' on Mac/Intel Docker)
docker exec benchmarking-api python -c "from runner.benchmark_runner import _resolve_device; print(_resolve_device('auto'))"
```

---

## 4. Access the Web App & Run a Benchmark

1. Open your browser on the same machine:
   - **Web Application:** [http://localhost:5173](http://localhost:5173)
   - **FastAPI Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
2. **Sign Up / Log In:** Click **Create an account** on the login screen and sign in.
3. **Create a Project:** Click **+ New project**, name your project, and open it.
4. **Configure & Run a Benchmark (3 Modes):**
   - **Model vs Model:** Leave **Benchmark Test Set** on **`+ Upload New Frozen Test Dataset`** (leave **Clips to Evaluate** blank to evaluate all clips), upload your clips `.zip` and Ground Truth `.json`/`.zip`, upload 2+ `.pth` checkpoints, and click **Run Benchmark & Rank Candidate Models**.
   - **Model vs Human:** Upload clips `.zip` + Human-annotated Ground Truth `.json`/`.zip`, select/upload your `.pth` checkpoint, and run inference against the human baseline.
   - **Human vs Human:** Upload Ground Truth `.json`/`.zip` plus the `.json`/`.zip` annotations from 2–3+ human annotators on the same clips to rank annotator accuracy and inspect event/ball mistakes.
5. **View & Download Results:** Watch live per-clip progress (`docker compose logs -f api` also streams runner logs), then download the **PDF**, **Excel (`.xlsx`)**, and **CSV** reports when `completed`.

*(Large binary `.pth` checkpoints and `.mp4`/`.zip` clip archives are excluded from Git via `.gitignore` and uploaded through the Web UI or placed in a local folder for CLI mode.)*

---

## 5. Stop, Restart & Pull Updates

```bash
# Stop containers (preserves database and uploaded storage)
docker compose down

# Start again later without rebuilding
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d   # NVIDIA GPU
docker compose up -d                                                 # Mac / CPU

# Pull new updates from GitHub and rebuild (keeps database & uploaded files intact)
# Standard Windows / Mac laptop:
git pull origin main
docker compose up --build -d

# NVIDIA GPU laptop:
git pull origin main
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d
```

See [DOCKER_GUIDE.md](DOCKER_GUIDE.md) and [TECH_LEAD_CHECKLIST.md](TECH_LEAD_CHECKLIST.md) for additional reference.

---

## 6. Terminal GPU CLI Mode (NVIDIA CUDA & Windows Intel DirectML)

To run a complete benchmark over a single folder containing `.pth` model(s), `.mp4` clips, and `.json` Ground Truth files and generate the **Executive PDF + Excel + CSV** reports directly from the terminal:

```bash
python run_gpu_benchmark.py --folder "path/to/your/data_folder"
```
Outputs are saved to `gpu_benchmark_results/benchmark_report.pdf`, `benchmark_results.xlsx`, and `benchmark_results.csv`.
- **NVIDIA GPU (Windows/Linux):** Uses CUDA automatically (`chunk_size=10`).
- **Intel UHD / AMD GPU (Windows):** With `torch-directml` installed (`pip install torch-directml`), runs on DirectML GPU (`chunk_size=5`) safely within a < 4 GB memory footprint.

---

## 7. Architecture & Docker Services

| Container Name | Service | Tech Stack | Port Mapping | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **`benchmarking-frontend`** | Web Client | React 19, TypeScript, Vite, Nginx Alpine | `5173:80` | Production UI with Nginx reverse proxy (`/api/`) and 50 GB upload support |
| **`benchmarking-api`** | Backend Engine | FastAPI, PyTorch, OpenCV, FFmpeg, ReportLab | `8000:8000` | Automated model evaluation runner, metrics engine, and PDF/Excel/CSV report generator |
| **`benchmarking-postgres`** | Database | PostgreSQL 16 Alpine | `5433:5432` | Relational store for users, projects, tasks, models, and benchmark telemetry |

---

## 8. Core Benchmarking Capabilities

1. **Model-vs-Model Benchmark:**
   - Compares 2 or more candidate model checkpoints (`.pth`) against a frozen Ground Truth dataset.
   - Evaluates frame-indexed ball tracking accuracy: Precision, Recall, F1, Mean Center Error (px), and **Ball Center (`<=5 px`) vs Edge (`5–15 px`) vs Outside (`>15 px`)** placement.
   - Evaluates cricket temporal events: **Release**, **Pitching**, and **Impact** within ±1, ±2, and ±5 frame thresholds.
   - Generates an **executive PDF benchmark report** + Excel + CSV exports.
   - Checks an automated **Production Quality Gate (e.g. 80%)** and designates the winner for the Prediction API.
2. **Model-vs-Human Benchmark:**
   - Runs a `.pth` checkpoint on uploaded video clips and evaluates predictions directly against Human-annotated Ground Truth JSONs (Ball Center/Edge/Outside, Precision/Recall/F1, and Release/Pitching/Impact frame mistakes) with live progress and PDF/Excel/CSV export.
3. **Human-vs-Human Accuracy Audit:**
   - Evaluates 2, 3, or more human annotators against Ground Truth on the same clips, ranks annotators from `#1` most accurate downward, highlights exact frame mistakes vs majority consensus on Release/Pitching/Impact, and flags ball clicks placed on the **edge** or **outside** the ball, with full PDF/Excel/CSV export.
4. **Resilient Execution:**
   - **Smart Resume:** Completed clip predictions are preserved; interrupted runs resume without repeating completed clips, and tasks interrupted by a server restart automatically surface the **Retry / Resume Benchmark** button.
   - **Chunked Memory Streaming:** Model spatial passes process small frame chunks and immediately offload heatmaps to CPU RAM to prevent GPU out-of-memory crashes.
   - **Streaming Uploads:** Benchmark ZIP uploads stream to disk in 4 MB chunks and automatically remove the temporary `.zip` after extraction.

---

## 9. Local Native Development (Without Docker)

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
