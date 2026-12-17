from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.config import settings
from app.core.database import get_db
from app.models.annotation import AnnotationFile
from app.models.annotator import Annotator
from app.models.model_registry import ModelRegistry
from app.models.dataset import Dataset
from app.models.user import User
from app.services.normalization import load_and_normalize

router = APIRouter(prefix="/projects/{project_id}/uploads", tags=["Uploads"])


@router.post("/annotation")
def upload_annotation(
    project_id: int,
    file: UploadFile = File(...),
    source_type: str = Form(...),
    dataset_id: int | None = Form(None),
    annotator_id: int | None = Form(None),
    model_id: int | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)
    if dataset_id:
        d = db.get(Dataset, dataset_id)
        if not d or d.project_id != project_id: raise HTTPException(status_code=400, detail="Dataset does not belong to this project")
    if source_type == "human":
        a = db.get(Annotator, annotator_id)
        if not a or a.project_id != project_id: raise HTTPException(status_code=400, detail="Annotator does not belong to this project")
    elif source_type == "model":
        m = db.get(ModelRegistry, model_id)
        if not m or m.project_id != project_id: raise HTTPException(status_code=400, detail="Model does not belong to this project")

    if source_type not in {"human", "model", "ground_truth"}:
        raise HTTPException(status_code=400, detail="source_type must be human, model, or ground_truth")
    if source_type == "human" and not annotator_id:
        raise HTTPException(status_code=400, detail="Select an annotator before uploading human JSON files")
    if source_type == "model" and not model_id:
        raise HTTPException(status_code=400, detail="Select a model before uploading model JSON files")

    if not file.filename or not file.filename.lower().endswith(".json"):
        raise HTTPException(status_code=400, detail="Only JSON files are supported")

    data = file.file.read()
    # Uncapped upload size
    pass

    project_dir = Path(settings.storage_dir) / str(project_id) / "annotations"
    project_dir.mkdir(parents=True, exist_ok=True)
    target = project_dir / f"{uuid4().hex}_{Path(file.filename).name}"
    target.write_bytes(data)

    try:
        normalized = load_and_normalize(target)
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=f"Invalid annotation JSON: {exc}")

    annotation = AnnotationFile(
        project_id=project_id,
        dataset_id=dataset_id,
        annotator_id=annotator_id,
        model_id=model_id,
        file_name=file.filename,
        file_path=str(target),
        source_type=source_type,
        file_size=len(data),
        normalized_count=len(normalized),
        upload_status="validated",
    )
    db.add(annotation)
    db.commit()
    db.refresh(annotation)

    return {
        "id": annotation.id,
        "file_name": annotation.file_name,
        "source_type": annotation.source_type,
        "normalized_count": annotation.normalized_count,
        "status": annotation.upload_status,
    }


@router.post("/annotations-batch")
async def upload_annotations_batch(
    project_id: int,
    files: list[UploadFile] = File(...),
    source_type: str = Form(...),
    dataset_id: int | None = Form(None),
    annotator_id: int | None = Form(None),
    model_id: int | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload many JSON annotation files in one request.

    The frontend uses this for folder/multi-file uploads. Each file is still
    normalized and stored as an independent AnnotationFile so the comparison
    engine remains unchanged.
    """
    get_owned_project(project_id, user, db)
    if dataset_id:
        d = db.get(Dataset, dataset_id)
        if not d or d.project_id != project_id: raise HTTPException(status_code=400, detail="Dataset does not belong to this project")
    if source_type == "human":
        a = db.get(Annotator, annotator_id)
        if not a or a.project_id != project_id: raise HTTPException(status_code=400, detail="Annotator does not belong to this project")
    elif source_type == "model":
        m = db.get(ModelRegistry, model_id)
        if not m or m.project_id != project_id: raise HTTPException(status_code=400, detail="Model does not belong to this project")
    if source_type not in {"human", "model", "ground_truth"}:
        raise HTTPException(status_code=400, detail="source_type must be human, model, or ground_truth")
    if source_type == "human" and not annotator_id:
        raise HTTPException(status_code=400, detail="Select an annotator before uploading human JSON files")
    if source_type == "model" and not model_id:
        raise HTTPException(status_code=400, detail="Select a model before uploading model JSON files")
    if not files:
        raise HTTPException(status_code=400, detail="At least one JSON or ZIP file is required")

    import io
    from zipfile import ZipFile, BadZipFile

    project_dir = Path(settings.storage_dir) / str(project_id) / "annotations"
    project_dir.mkdir(parents=True, exist_ok=True)
    created = []
    failed = []

    def _store_single_json(fname: str, raw_bytes: bytes):
        target = project_dir / f"{uuid4().hex}_{Path(fname).name}"
        target.write_bytes(raw_bytes)
        try:
            normalized = load_and_normalize(target)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        annotation = AnnotationFile(
            project_id=project_id,
            dataset_id=dataset_id,
            annotator_id=annotator_id if source_type == "human" else None,
            model_id=model_id if source_type == "model" else None,
            file_name=Path(fname).name,
            file_path=str(target),
            source_type=source_type,
            file_size=len(raw_bytes),
            normalized_count=len(normalized),
            upload_status="validated",
        )
        db.add(annotation)
        db.flush()
        created.append({
            "id": annotation.id,
            "file_name": annotation.file_name,
            "source_type": annotation.source_type,
            "normalized_count": annotation.normalized_count,
            "status": annotation.upload_status,
        })

    for file in files:
        try:
            name = (file.filename or "").lower()
            data = await file.read()
            if name.endswith(".zip"):
                try:
                    with ZipFile(io.BytesIO(data)) as z:
                        json_entries = [
                            info for info in z.infolist()
                            if not info.is_dir()
                            and info.filename.lower().endswith(".json")
                            and not Path(info.filename).name.startswith(".")
                            and "__MACOSX" not in info.filename
                        ]
                        if not json_entries:
                            raise ValueError(f"ZIP {file.filename} contains no JSON files")
                        for info in json_entries:
                            _store_single_json(Path(info.filename).name, z.read(info))
                except BadZipFile as exc:
                    raise ValueError(f"Invalid ZIP archive: {file.filename}") from exc
            elif name.endswith(".json"):
                _store_single_json(file.filename, data)
            else:
                raise ValueError("Only JSON or ZIP files are supported")
        except Exception as exc:
            failed.append({"file_name": file.filename or "unknown", "error": str(exc)[:500]})

    db.commit()
    return {"uploaded": created, "failed": failed, "uploaded_count": len(created), "failed_count": len(failed)}

@router.post("/checkpoints")
async def upload_checkpoints_batch(
    project_id: int,
    files: list[UploadFile] = File(...),
    model_ids: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload one .pth checkpoint per model for checkpoint-only Model-vs-Model tasks."""
    from app.models.model_checkpoint import ModelCheckpoint
    from app.services.checkpoints import inspect_checkpoint
    import shutil

    get_owned_project(project_id, user, db)
    try:
        ids = [int(x.strip()) for x in model_ids.split(",") if x.strip()]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="model_ids must be comma-separated integers") from exc
    if len(files) != len(ids):
        raise HTTPException(status_code=400, detail="Provide exactly one .pth file for each model")

    checkpoint_dir = Path(settings.storage_dir) / str(project_id) / "checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    uploaded = []

    for file, model_id in zip(files, ids):
        model = db.get(ModelRegistry, model_id)
        if not model or model.project.user_id != user.id:
            raise HTTPException(status_code=400, detail=f"Model {model_id} does not belong to your account")
        if not file.filename or Path(file.filename).suffix.lower() not in {".pth", ".pt"}:
            raise HTTPException(status_code=400, detail=f"{file.filename or 'File'} must be a .pth or .pt checkpoint")
        target = checkpoint_dir / f"{uuid4().hex}_{Path(file.filename).name}"
        try:
            with target.open("wb") as out_file:
                shutil.copyfileobj(file.file, out_file, length=4 * 1024 * 1024)
            file_size = target.stat().st_size
            metadata = inspect_checkpoint(target)
        except Exception as exc:
            target.unlink(missing_ok=True)
            raise HTTPException(status_code=422, detail=f"Invalid checkpoint {file.filename}: {exc}") from exc

        old = db.query(ModelCheckpoint).filter(ModelCheckpoint.model_id == model_id).first()
        if old:
            Path(old.file_path).unlink(missing_ok=True)
            old.file_name = file.filename
            old.file_path = str(target)
            old.file_size = file_size
            old.sha256 = metadata["sha256"]
            old.metadata_json = metadata
        else:
            db.add(ModelCheckpoint(project_id=model.project_id, model_id=model_id, file_name=file.filename, file_path=str(target), file_size=file_size, sha256=metadata["sha256"], metadata_json=metadata))
        uploaded.append({"model_id": model_id, "model_name": model.name, "file_name": file.filename, "metadata": metadata})

    db.commit()
    return {"uploaded": uploaded, "uploaded_count": len(uploaded)}
