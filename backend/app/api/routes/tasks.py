from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import json, re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_owned_project
from app.core.database import SessionLocal, get_db
from app.core.config import settings
from app.models.task import BenchmarkTask, TaskParticipant
from app.models.annotation import AnnotationFile
from app.models.dataset import Dataset
from app.models.annotator import Annotator
from app.models.model_registry import ModelRegistry
from app.models.user import User
from app.schemas.task import TaskCreate, TaskResponse, BatchRunResponse
from app.services.normalization import load_and_normalize
from app.services.comparison import human_vs_human, model_vs_human
from app.models.model_checkpoint import ModelCheckpoint
from app.services.human_eval import evaluate_human_vs_ground_truth, load_cricket_clips
from app.services.mvm_benchmark import run_benchmark
from app.services.reporting import create_csv, create_excel, create_pdf

router = APIRouter(prefix="/projects/{project_id}/tasks", tags=["Benchmark Tasks"])
_EXECUTOR = ThreadPoolExecutor(max_workers=4)


def _task_response(task: BenchmarkTask) -> dict:
    return {
        "id": task.id, "project_id": task.project_id, "name": task.name,
        "pipeline_type": task.pipeline_type, "dataset_id": task.dataset_id,
        "iou_threshold": task.iou_threshold, "status": task.status,
        "config_json": task.config_json, "summary_json": task.summary_json,
        "error_message": task.error_message, "created_at": task.created_at,
        "started_at": task.started_at, "completed_at": task.completed_at,
        "participants": [{"participant_type": p.participant_type, "participant_id": p.participant_id, "display_name": p.display_name} for p in sorted(task.participants, key=lambda x: x.order_index)],
    }


def _validate_participants(db: Session, project_id: int, payload: TaskCreate):
    ps = payload.participants
    if payload.dataset_id is None:
        raise HTTPException(400, "A benchmark dataset is required")
    dataset = db.get(Dataset, payload.dataset_id)
    if not dataset or dataset.project_id != project_id:
        raise HTTPException(400, "Dataset does not belong to this project")
    is_mvm_dataset = (dataset.metadata_json or {}).get("kind") == "mvm_benchmark"

    if payload.pipeline_type == "human_vs_human" and (len(ps) < 2 or any(p.participant_type != "human" for p in ps)):
        raise HTTPException(400, "Human vs Human requires at least 2 human annotators")
    if payload.pipeline_type == "model_vs_human":
        if is_mvm_dataset:
            if len(ps) < 1 or any(p.participant_type != "model" for p in ps):
                raise HTTPException(400, "Model vs Human requires at least 1 model checkpoint to evaluate against Human Ground Truth")
        elif sum(p.participant_type == "model" for p in ps) != 1 or sum(p.participant_type == "human" for p in ps) < 1:
            raise HTTPException(400, "Model vs Human requires 1 model and at least 1 human annotator")
    if payload.pipeline_type == "model_vs_model":
        if len(ps) < 2 or any(p.participant_type != "model" for p in ps):
            raise HTTPException(400, "Model vs Model requires at least 2 models")
        if not is_mvm_dataset:
            raise HTTPException(400, "Model vs Model requires a Frozen Benchmark Dataset with Ground Truth")
    for p in ps:
        if p.participant_type == "human":
            obj = db.get(Annotator, p.participant_id)
            if not obj or obj.project_id != project_id:
                raise HTTPException(400, f"Invalid human participant {p.participant_id}")
        else:
            obj = db.get(ModelRegistry, p.participant_id)
            if not obj or obj.project.user_id != dataset.project.user_id:
                raise HTTPException(400, f"Invalid model participant {p.participant_id}")


def _participant_items(db: Session, task: BenchmarkTask, p: TaskParticipant):
    q = select(AnnotationFile).where(AnnotationFile.project_id == task.project_id, AnnotationFile.dataset_id == task.dataset_id, AnnotationFile.source_type == p.participant_type)
    if p.participant_type == "human":
        q = q.where(AnnotationFile.annotator_id == p.participant_id)
    else:
        q = q.where(AnnotationFile.model_id == p.participant_id)
    files = list(db.scalars(q.order_by(AnnotationFile.id.asc())))
    if not files:
        raise ValueError(f"No JSON files uploaded for {p.display_name} in this task's dataset")
    items = []
    for f in files:
        items.extend(load_and_normalize(f.file_path))
    merged = {}
    for item in items:
        merged.setdefault(str(item["item_id"]), item)
    return list(merged.values())


def _report_paths(project_id: int, task: BenchmarkTask):
    d = Path(settings.storage_dir) / str(project_id) / "task_reports"
    d.mkdir(parents=True, exist_ok=True)
    stem = f"task_{task.id}_{re.sub(r'[^A-Za-z0-9._-]+', '_', task.name).strip('_')[:80]}"
    return {"pdf": d / f"{stem}.pdf", "xlsx": d / f"{stem}.xlsx", "csv": d / f"{stem}.csv"}


def _participant_paths(db: Session, task: BenchmarkTask, p: TaskParticipant) -> list[Path]:
    q = select(AnnotationFile).where(
        AnnotationFile.project_id == task.project_id,
        AnnotationFile.dataset_id == task.dataset_id,
        AnnotationFile.source_type == p.participant_type,
    )
    if p.participant_type == "human":
        q = q.where(AnnotationFile.annotator_id == p.participant_id)
    else:
        q = q.where(AnnotationFile.model_id == p.participant_id)
    files = list(db.scalars(q.order_by(AnnotationFile.id.asc())))
    if not files:
        raise ValueError(f"No JSON files uploaded for {p.display_name} in this task's dataset")
    return [Path(f.file_path) for f in files]


def _ground_truth_paths(db: Session, task: BenchmarkTask, dataset: Dataset | None) -> list[Path]:
    q = select(AnnotationFile).where(
        AnnotationFile.project_id == task.project_id,
        AnnotationFile.dataset_id == task.dataset_id,
        AnnotationFile.source_type == "ground_truth",
    ).order_by(AnnotationFile.id.asc())
    gt_files = [Path(f.file_path) for f in db.scalars(q)]
    if gt_files:
        return gt_files
    meta = (dataset.metadata_json or {}) if dataset else {}
    if meta.get("kind") == "mvm_benchmark" and meta.get("reference_root"):
        ref_root = Path(meta["reference_root"])
        if ref_root.exists():
            return sorted(ref_root.rglob("*.json"))
    return []


def _run_checkpoint_benchmark(db: Session, task: BenchmarkTask, ps: list[TaskParticipant], dataset: Dataset, report_kind: str):
    if not dataset or (dataset.metadata_json or {}).get("kind") != "mvm_benchmark":
        raise ValueError("Frozen benchmark dataset (clips ZIP + Human Ground Truth JSON) is required")
    model_paths = []
    for p in ps:
        checkpoint = db.query(ModelCheckpoint).filter(ModelCheckpoint.model_id == p.participant_id).first()
        if not checkpoint:
            raise ValueError(f"No .pth checkpoint uploaded for {p.display_name}")
        model_paths.append((p.display_name, Path(checkpoint.file_path), checkpoint.metadata_json or {}))
    output_root = Path(settings.storage_dir) / str(task.project_id) / "mvm_runs" / f"task_{task.id}"
    summary = run_benchmark(
        task.id,
        model_paths,
        dataset.metadata_json,
        output_root,
        point_tolerance=20,
        device=settings.benchmark_device,
        report_kind=report_kind,
    )

    now_dt = datetime.now(timezone.utc)
    for mstat in summary.get("models", []):
        p_match = next((p for p in ps if p.display_name == mstat["model"]), None)
        if p_match:
            reg = db.get(ModelRegistry, p_match.participant_id)
            if reg:
                reg.latest_rank = mstat.get("rank")
                reg.latest_benchmark_date = now_dt
                reg.checkpoint_size_mb = mstat.get("checkpoint_metadata", {}).get("checkpoint_size_mb")

    _update_progress(output_root, status="running", phase="selection", latest="Evaluation complete — selecting benchmark winner.")
    best_name = (summary.get("best_model") or {}).get("model")
    winner = next((p for p in ps if p.display_name == best_name), None)
    if winner:
        registry = db.get(ModelRegistry, winner.participant_id)
        cp = db.query(ModelCheckpoint).filter(ModelCheckpoint.model_id == registry.id).first() if registry else None
        if registry and cp:
            registry.version = f"benchmark-task-{task.id}-rank-1"
            registry.description = ((registry.description or "").strip() + f" Selected as benchmark winner for task {task.id}.").strip()
            prod = Path(settings.storage_dir) / str(task.project_id) / "production"
            prod.mkdir(parents=True, exist_ok=True)
            selected = {"model_id": registry.id, "model": registry.name, "version": registry.version, "task_id": task.id, "checkpoint": cp.file_path, "status": "selected"}
            (prod / "selected_model.json").write_text(json.dumps(selected, indent=2), encoding="utf-8")
            summary["deployment"] = {"selected_model_id": registry.id, "selected_model": registry.name, "registry_status": "selected", "prediction_api_status": "ready"}

    _update_progress(output_root, status="running", phase="reporting", latest="Generating PDF, Excel and CSV reports…")
    summary["reports"] = {"status": "generating"}
    task.summary_json = summary
    db.commit()
    report_paths = _generate_reports(task.project_id, task, summary)
    summary["reports"] = {"status": "ready", "files": report_paths}
    task.summary_json = summary
    task.status = "completed"
    task.completed_at = datetime.now(timezone.utc)
    db.commit()
    _update_progress(output_root, status="completed", phase="completed", completed_models=len(model_paths), current_model=None, latest="Benchmark completed — reports and prediction API are ready.")


def _generate_reports(project_id: int, task: BenchmarkTask, summary: dict):
    paths = _report_paths(project_id, task)
    create_pdf(summary, str(paths["pdf"]))
    create_excel(summary, str(paths["xlsx"]))
    create_csv(summary, str(paths["csv"]))
    return {k: str(v) for k, v in paths.items()}


def _update_progress(root: Path, **updates):
    p = root / "progress.json"
    state = {}
    if p.exists():
        try:
            state = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    state.update(updates)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _run_task(task_id: int):
    db = SessionLocal()
    task = None
    try:
        task = db.get(BenchmarkTask, task_id)
        if not task:
            return
        task.status = "running"
        task.started_at = datetime.now(timezone.utc)
        task.error_message = None
        db.commit()
        ps = sorted(task.participants, key=lambda x: x.order_index)
        names = [p.display_name for p in ps]

        dataset = db.get(Dataset, task.dataset_id) if task.dataset_id else None
        is_mvm_dataset = bool(dataset and (dataset.metadata_json or {}).get("kind") == "mvm_benchmark")

        if task.pipeline_type == "model_vs_model":
            _run_checkpoint_benchmark(db, task, ps, dataset, "model_vs_model_benchmark")
            return

        if task.pipeline_type == "model_vs_human" and is_mvm_dataset:
            _run_checkpoint_benchmark(db, task, ps, dataset, "model_vs_human_benchmark")
            return

        if task.pipeline_type == "human_vs_human":
            gt_paths = _ground_truth_paths(db, task, dataset)
            if gt_paths:
                gt_clips = load_cricket_clips(gt_paths)
                annotators_by_sid = {
                    p.display_name: load_cricket_clips(_participant_paths(db, task, p))
                    for p in ps
                }
                summary = evaluate_human_vs_ground_truth(gt_clips, annotators_by_sid, point_tolerance=20.0)
                task.summary_json = summary
                db.commit()
                report_paths = _generate_reports(task.project_id, task, summary)
                summary["reports"] = {"status": "ready", "files": report_paths}
                task.summary_json = summary
                task.status = "completed"
                task.completed_at = datetime.now(timezone.utc)
                db.commit()
                return
            datasets = [_participant_items(db, task, p) for p in ps]
            summary = human_vs_human(datasets, task.iou_threshold, names)
        else:
            datasets = [_participant_items(db, task, p) for p in ps]
            model_index = next(i for i, p in enumerate(ps) if p.participant_type == "model")
            human_indices = [i for i, p in enumerate(ps) if p.participant_type == "human"]
            summary = model_vs_human(datasets[model_index], [datasets[i] for i in human_indices], task.iou_threshold, names[model_index], [names[i] for i in human_indices])
        task.summary_json = summary
        task.status = "completed"
        task.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        task = db.get(BenchmarkTask, task_id)
        if task:
            task.status = "failed"
            task.error_message = str(exc)[:2000]
            db.commit()
    finally:
        db.close()


@router.post("", response_model=TaskResponse, status_code=201)
def create_task(project_id: int, payload: TaskCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    _validate_participants(db, project_id, payload)
    task = BenchmarkTask(project_id=project_id, name=payload.name, pipeline_type=payload.pipeline_type, dataset_id=payload.dataset_id, iou_threshold=payload.iou_threshold, status="ready", config_json={"participant_count": len(payload.participants)})
    db.add(task); db.flush()
    for i, p in enumerate(payload.participants):
        db.add(TaskParticipant(task_id=task.id, participant_type=p.participant_type, participant_id=p.participant_id, display_name=p.display_name, order_index=i))
    db.commit(); db.refresh(task)
    return _task_response(task)


@router.get("", response_model=list[TaskResponse])
def list_tasks(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    return [_task_response(x) for x in db.scalars(select(BenchmarkTask).where(BenchmarkTask.project_id == project_id).order_by(BenchmarkTask.id.desc()))]


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(project_id: int, task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db); task = db.get(BenchmarkTask, task_id)
    if not task or task.project_id != project_id: raise HTTPException(404, "Task not found")
    return _task_response(task)


@router.get("/{task_id}/progress")
def task_progress(project_id: int, task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    task = db.get(BenchmarkTask, task_id)
    if not task or task.project_id != project_id: raise HTTPException(404, "Task not found")
    dataset = db.get(Dataset, task.dataset_id) if task.dataset_id else None
    is_mvm_dataset = bool(dataset and (dataset.metadata_json or {}).get("kind") == "mvm_benchmark")
    if task.pipeline_type != "model_vs_model" and not (task.pipeline_type == "model_vs_human" and is_mvm_dataset):
        return {"status": task.status, "phase": "completed" if task.status == "completed" else task.status, "models": []}
    root = Path(settings.storage_dir) / str(project_id) / "mvm_runs" / f"task_{task.id}"
    state = {"status": "waiting" if task.status in {"ready", "queued"} else task.status, "phase": task.status, "total_models": len(task.participants), "completed_models": 0, "current_model": None, "models": []}
    state_file = root / "progress.json"
    if state_file.exists():
        try: state.update(json.loads(state_file.read_text(encoding="utf-8")))
        except Exception: pass
    dataset = db.get(Dataset, task.dataset_id) if task.dataset_id else None
    meta = (dataset.metadata_json or {}) if dataset else {}
    state["evaluated_clips"] = meta.get("evaluated_clips", meta.get("clip_limit", 0))
    state["total_clips"] = meta.get("total_clips", state["evaluated_clips"])
    state["ground_truth"] = {"status": "validated" if meta.get("ground_truth", {}).get("coverage") is not None else "not validated", "coverage": meta.get("ground_truth", {}).get("coverage")}
    models = []
    for i, p in enumerate(sorted(task.participants, key=lambda x: x.order_index), 1):
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", p.display_name)
        out = root / "predictions" / safe
        generated = sorted(x.name for x in out.glob("*.json") if x.name != "progress.json") if out.exists() else []
        log = out / "runner.log"
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
        ps = out / "progress.json"
        detail = {}
        if ps.exists():
            try: detail = json.loads(ps.read_text(encoding="utf-8"))
            except Exception: pass
        phase = detail.get("phase")
        status = detail.get("status", "completed" if generated and len(generated) >= state["evaluated_clips"] else "pending")
        if state.get("current_model") == p.display_name and state.get("phase") in {"evaluating", "selection", "reporting"}:
            status = state.get("phase")
        models.append({"name": p.display_name, "index": i, "status": status, "phase": phase or state.get("phase"), "processed": detail.get("processed", len(generated)), "total": detail.get("total", state["evaluated_clips"]), "generated_json": len(generated), "generated_files": generated[:200], "latest": detail.get("latest") or (lines[-1] if lines else None), "last_video": detail.get("last_video"), "last_json": detail.get("last_json"), "evaluation_clip": state.get("evaluation_clip", 0) if state.get("current_model") == p.display_name else 0, "evaluation_total": state.get("evaluation_total", state["evaluated_clips"]) if state.get("current_model") == p.display_name else state["evaluated_clips"]})
    state["models"] = models
    state["completed_models"] = max(int(state.get("completed_models", 0)), sum(m["status"] == "completed" for m in models))
    state["current_model"] = next((m["name"] for m in models if m["status"] in {"running", "evaluating", "selection", "reporting"}), state.get("current_model"))
    return state


@router.post("/{task_id}/run", response_model=TaskResponse, status_code=202)
def run_task(project_id: int, task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db); task = db.get(BenchmarkTask, task_id)
    if not task or task.project_id != project_id: raise HTTPException(404, "Task not found")
    if task.status == "running": return _task_response(task)
    task.status = "queued"; task.error_message = None; db.commit(); db.refresh(task); _EXECUTOR.submit(_run_task, task.id); return _task_response(task)


@router.post("/run-batch", response_model=BatchRunResponse, status_code=202)
def run_batch(project_id: int, task_ids: list[int], user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db); created = []; failed = []
    for tid in task_ids:
        task = db.get(BenchmarkTask, tid)
        if not task or task.project_id != project_id:
            failed.append({"task_id": tid, "error": "Task not found"}); continue
        if task.status in {"running", "queued"}: continue
        task.status = "queued"; task.error_message = None; created.append(_task_response(task)); _EXECUTOR.submit(_run_task, task.id)
    db.commit(); return {"created": created, "failed": failed}
