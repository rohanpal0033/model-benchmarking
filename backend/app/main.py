from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import Base, engine
from app import models  # noqa: F401
from app.api.routes import auth, projects, resources, uploads, comparisons, reports, tasks, task_reports, benchmark, prediction, services_route

Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)

# For the MVP this creates tables automatically.
# Alembic can replace this in production.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Backend for Human-vs-Human IAA/IRR, Model-vs-Human, and Ground-Truth Model-vs-Model benchmarking.",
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
