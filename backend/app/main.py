from contextlib import asynccontextmanager
from pathlib import Path
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app import models  # noqa: F401
from app.models.task import BenchmarkTask
from app.api.routes import auth, projects, resources, uploads, comparisons, reports, tasks, task_reports, benchmark, prediction, services_route

Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)

# For the MVP this creates tables automatically.
# Alembic can replace this in production.
Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Any task still marked running/queued when the server boots was interrupted by a restart.
    db = SessionLocal()
    try:
        stale = db.query(BenchmarkTask).filter(BenchmarkTask.status.in_(["running", "queued"])).all()
        for task in stale:
            task.status = "failed"
            task.error_message = (
                "Benchmark was interrupted by a server or Docker restart. "
                "Click Retry / Resume Benchmark to continue without re-running completed clips."
            )
            progress_file = Path(settings.storage_dir) / str(task.project_id) / "mvm_runs" / f"task_{task.id}" / "progress.json"
            if progress_file.exists():
                try:
                    data = json.loads(progress_file.read_text(encoding="utf-8"))
                    data["status"] = "failed"
                    data["latest"] = task.error_message
                    progress_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
                except Exception:
                    pass
        if stale:
            db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Backend for Human-vs-Human IAA/IRR, Model-vs-Human, and Ground-Truth Model-vs-Model benchmarking.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(resources.router, prefix="/api/v1")
app.include_router(uploads.router, prefix="/api/v1")
app.include_router(comparisons.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")
app.include_router(task_reports.router, prefix="/api/v1")
app.include_router(benchmark.router, prefix="/api/v1")
app.include_router(prediction.router, prefix="/api/v1")
app.include_router(services_route.router, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}


@app.get("/")
def root():
    return {
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/health",
    }
