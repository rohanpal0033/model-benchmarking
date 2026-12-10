from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.database import SessionLocal, get_db
from app.models.annotation import AnnotationFile
from app.models.comparison import Comparison, MetricResult
from app.models.user import User
from app.schemas.comparison import (
    ComparisonResponse,
    HumanComparisonRequest,
    ModelBenchmarkRequest,
)
from app.services.comparison import human_vs_human, model_vs_human
from app.services.normalization import load_and_normalize

router = APIRouter(prefix="/projects/{project_id}/comparisons", tags=["Comparisons"])


def _load_file(db: Session, project_id: int, file_id: int) -> AnnotationFile:
    obj = db.get(AnnotationFile, file_id)
    if not obj or obj.project_id != project_id:
        raise ValueError(f"Annotation file {file_id} not found in project")
    return obj


def _store_metrics(db: Session, comparison_id: int, summary: dict):
    def walk(obj, prefix=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, (int, float)):
                    yield prefix + k, float(v)
                elif isinstance(v, dict):
                    yield from walk(v, prefix + k + ".")
    for name, value in walk(summary):
        db.add(MetricResult(
            comparison_id=comparison_id,
            metric_name=name,
            scope="summary",
            value=value,
        ))


def _run_human(comparison_id: int):
    db = SessionLocal()
    try:
        comp = db.get(Comparison, comparison_id)
        comp.status = "running"
        db.commit()

        file_ids = comp.config_json["annotation_file_ids"]
        threshold = float(comp.config_json["iou_threshold"])
        items = [load_and_normalize(_load_file(db, comp.project_id, fid).file_path) for fid in file_ids]

        summary = human_vs_human(items, threshold)
        comp.summary_json = summary
        comp.status = "completed"
        comp.completed_at = datetime.now(timezone.utc)
        _store_metrics(db, comp.id, summary)
        db.commit()
    except Exception as exc:
        db.rollback()
        comp = db.get(Comparison, comparison_id)
        if comp:
            comp.status = "failed"
            comp.error_message = str(exc)[:2000]
            db.commit()
    finally:
        db.close()


def _run_model(comparison_id: int):
    db = SessionLocal()
    try:
        comp = db.get(Comparison, comparison_id)
        comp.status = "running"
        db.commit()

        cfg = comp.config_json
        model_file = _load_file(db, comp.project_id, cfg["model_annotation_file_id"])
        human_files = [
            _load_file(db, comp.project_id, fid)
            for fid in cfg["human_annotation_file_ids"]
        ]
        model_items = load_and_normalize(model_file.file_path)
        human_items = [load_and_normalize(x.file_path) for x in human_files]

        summary = model_vs_human(model_items, human_items, float(cfg["iou_threshold"]))
        comp.summary_json = summary
        comp.status = "completed"
        comp.completed_at = datetime.now(timezone.utc)
        _store_metrics(db, comp.id, summary)
        db.commit()
    except Exception as exc:
        db.rollback()
        comp = db.get(Comparison, comparison_id)
        if comp:
            comp.status = "failed"
            comp.error_message = str(exc)[:2000]
            db.commit()
    finally:
        db.close()


@router.post("/human-vs-human", response_model=ComparisonResponse, status_code=202)
def create_human_comparison(
    project_id: int,
    payload: HumanComparisonRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)

    for fid in payload.annotation_file_ids:
        obj = _load_file(db, project_id, fid)
        if obj.source_type != "human":
            raise HTTPException(status_code=400, detail=f"File {fid} is not a human annotation")

    comp = Comparison(
        project_id=project_id,
        comparison_type="human_vs_human",
        status="pending",
        config_json=payload.model_dump(),
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)

    background_tasks.add_task(_run_human, comp.id)
    return comp


@router.post("/model-vs-human", response_model=ComparisonResponse, status_code=202)
def create_model_comparison(
    project_id: int,
    payload: ModelBenchmarkRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)

    model_file = _load_file(db, project_id, payload.model_annotation_file_id)
    if model_file.source_type != "model":
        raise HTTPException(status_code=400, detail="Model annotation file must have source_type=model")

    for fid in payload.human_annotation_file_ids:
        obj = _load_file(db, project_id, fid)
        if obj.source_type != "human":
            raise HTTPException(status_code=400, detail=f"File {fid} is not a human annotation")

    comp = Comparison(
        project_id=project_id,
        comparison_type="model_vs_human",
        status="pending",
        config_json=payload.model_dump(),
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)

    background_tasks.add_task(_run_model, comp.id)
    return comp


@router.get("", response_model=list[ComparisonResponse])
def list_comparisons(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)
    return list(
        db.query(Comparison)
        .filter(Comparison.project_id == project_id)
        .order_by(Comparison.id.desc())
        .all()
    )


@router.get("/{comparison_id}", response_model=ComparisonResponse)
def get_comparison(
    project_id: int,
    comparison_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)
    comp = db.get(Comparison, comparison_id)
    if not comp or comp.project_id != project_id:
        raise HTTPException(status_code=404, detail="Comparison not found")
    return comp
