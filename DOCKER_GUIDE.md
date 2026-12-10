# Step-by-Step Docker Guide (NVIDIA GPU Laptop, Mac, & Windows Intel Laptop)

All modes start the full 3-container stack:
- **Frontend (React + Nginx):** `http://localhost:5173`
- **Backend API (FastAPI + Swagger):** `http://localhost:8000/docs` (Health: `http://localhost:8000/health`)
- **Database (PostgreSQL 16):** `localhost:5433`

Inside the backend container, `BENCHMARK_DEVICE=auto` automatically searches for a GPU first and falls back to CPU if none is available.

---

## 1. NVIDIA GPU Laptop (Windows 11 or Linux — e.g. 16 GB NVIDIA GPU)

### Step 1: Prerequisites
- **On Windows:** Install the latest NVIDIA GeForce/Studio Driver on Windows, and install **Docker Desktop** with **WSL 2 backend** enabled (Settings -> General -> Use the WSL 2 based engine).
- **On Linux:** Install the NVIDIA Driver, Docker Engine, and the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).

### Step 2: Clone & Start with GPU Enabled
```bash
git clone <your-repo-url>
cd model
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d
```

### Step 3: Verify CUDA GPU Is Active Inside Docker
```bash
docker exec benchmarking-api python -c "from runner.benchmark_runner import _resolve_device; print(_resolve_device('auto'))"
```
Expected output:
```text
cuda
```
*(If CUDA is unavailable or fails at runtime, the runner automatically falls back to `cpu`.)*

---

## 2. Mac (Apple Silicon M1/M2/M3/M4 or Intel Mac)

> **Note:** Docker Desktop on macOS runs Linux containers inside a Linux VM, so Apple Metal (`mps`) is not passed into Linux containers. Docker on Mac runs safely in CPU mode.

### Step 1: Prerequisites
- Install and open **Docker Desktop for Mac**.

### Step 2: Clone & Start
```bash
git clone <your-repo-url>
cd model
docker compose up --build -d
```

### Step 3: Verify Containers Are Healthy
```bash
docker ps
curl http://localhost:8000/health
```
Expected response:
```json
{"status":"ok","service":"Model Benchmarking Platform"}
```

---

## 3. Current Windows Laptop (Intel(R) UHD Graphics)

> **Note:** Docker Desktop on Windows only passes through NVIDIA GPUs into Linux containers (not Intel integrated UHD Graphics).
> - Use **Docker Mode** below to run the full web app (`frontend` + `api` + `postgres`) in CPU mode.
> - Use **Native Terminal Mode** if you want Intel UHD GPU acceleration via DirectML.

### Option A: Run Full Project in Docker (CPU Mode)
1. Open **Docker Desktop** on Windows and wait until it says **Engine running**.
2. Open PowerShell in the project folder and run:
   ```powershell
   cd C:\Users\edgef\Desktop\model
   docker compose up --build -d
   ```
3. Verify it is running:
   ```powershell
   docker ps
   curl.exe http://localhost:8000/health
   ```

### Option B: Run Fast Intel UHD GPU Inference Natively in Terminal
If you want to run a quick GPU-accelerated benchmark directly on Intel UHD Graphics (using `torch-directml` under a 4 GB memory cap):
```powershell
cd C:\Users\edgef\Desktop\model
python run_gpu_benchmark.py --folder "C:\path\to\folder_with_pth_clips_and_json"
```

---

## 4. How to Run a Benchmark in the Web App (All Machines)

1. Open **`http://localhost:5173`** in your browser.
2. **Sign up / Log in** to create an account.
3. **Create a Project** (e.g., `Ball Tracking`).
4. **Register Models** and upload your `.pth` checkpoints (e.g., `unified_model_it9_1_best.pth`, `unified_model_it9_10_best.pth`).
5. **Upload Dataset:** Upload your clips `.zip` (e.g., `clips.zip`) and Ground Truth `.json` annotations.
6. **Create & Start a Model-vs-Model Task**, watch live progress, and download the generated **PDF**, **Excel (`.xlsx`)**, and **CSV** reports.

---

## 5. Useful Management Commands

- **Check live backend logs (see whether GPU or CPU was selected):**
  ```bash
  docker compose logs -f api
  ```
- **Stop containers (keeps database data & uploaded files):**
  ```bash
  docker compose down
  ```
- **Start again later without rebuilding:**
  ```bash
  # On NVIDIA GPU laptop:
  docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d

  # On Mac / CPU laptop:
  docker compose up -d
  ```
