# Running Model Benchmarking Platform on Windows

This guide explains how to run the entire Model Benchmarking Platform on **Windows 10 / 11**.

---

## 1. Prerequisites to Install on Windows

1. **Python 3.11 or 3.12**
   - Download from [python.org](https://www.python.org/downloads/windows/).
   - ⚠️ **Important during installation**: Check the box that says **"Add Python to PATH"**.

2. **Node.js (LTS v18 or v20+)**
   - Download the Windows installer from [nodejs.org](https://nodejs.org/).

3. **PostgreSQL 16**
   - Download from [postgresql.org/download/windows](https://www.postgresql.org/download/windows/) (or use Docker desktop if you prefer).
   - During setup, set password: `benchmark`.
   - In `pgAdmin` or `psql`, create database `benchmarking` and user `benchmark` (or update `.env` to match your credentials):
     ```sql
     CREATE USER benchmark WITH PASSWORD 'benchmark';
     CREATE DATABASE benchmarking OWNER benchmark;
     GRANT ALL PRIVILEGES ON DATABASE benchmarking TO benchmark;
     ```
   - *Alternative (Docker)*: If you have Docker installed, simply run:
     ```cmd
     docker run -d --name benchmarking-postgres -e POSTGRES_DB=benchmarking -e POSTGRES_USER=benchmark -e POSTGRES_PASSWORD=benchmark -p 5432:5432 postgres:16
     ```

4. **(Optional) NVIDIA GPU Acceleration (CUDA)**
   - If your Windows machine has an NVIDIA graphics card, install CUDA Toolkit (12.1 or 12.4).
   - When installing PyTorch, install the CUDA-enabled build:
     ```cmd
     pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
     ```
   - The runner will automatically detect `cuda` and use full GPU acceleration.

---

## 2. Option A: 1-Click Startup (Recommended)

Double-click or run:
```cmd
run_windows.bat
```
This automatically:
- Creates the `.venv` virtual environment if not present.
- Installs/updates backend Python dependencies.
- Installs frontend `npm` packages.
- Launches the **Backend API** at `http://127.0.0.1:8000` in one window.
- Launches the **Frontend Web App** at `http://localhost:5173` in a second window.

---

## 3. Option B: Manual Terminal Execution

### Terminal 1: Backend
```cmd
cd backend
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
copy .env.example .env

REM (Optional: If using NVIDIA GPU, install CUDA PyTorch)
REM pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124

python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`

### Terminal 2: Frontend
```cmd
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```
- Web Application: `http://localhost:5173/`

---

## 4. Option C: Docker Desktop on Windows

If you have Docker Desktop running with WSL2 backend:
```cmd
docker compose up --build
```
This builds and runs PostgreSQL, FastAPI, and Vite inside Linux containers on your Windows PC.

---

## 5. Configuration (`backend\.env`)
Ensure `backend\.env` contains:
```env
DATABASE_URL=postgresql+psycopg://benchmark:benchmark@localhost:5432/benchmarking
STORAGE_DIR=./storage
MAX_BENCHMARK_UPLOAD_SIZE_MB=51200
BENCHMARK_DEVICE=auto
```
- `BENCHMARK_DEVICE=auto`: Automatically picks `cuda` if an NVIDIA GPU is available, or `cpu` otherwise.
