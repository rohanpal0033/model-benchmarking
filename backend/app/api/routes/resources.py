from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_owned_project
from app.core.database import get_db
from app.models.annotator import Annotator
from app.models.dataset import Dataset
from app.models.model_registry import ModelRegistry
from app.models.annotation import AnnotationFile
from app.models.user import User
from app.models.project import Project
from app.schemas.resources import (
    AnnotatorCreate, AnnotatorResponse,
    DatasetCreate, DatasetResponse,
    ModelCreate, ModelResponse,
    AnnotationFileResponse,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["Project Resources"])


@router.post("/datasets", response_model=DatasetResponse, status_code=201)
def create_dataset(project_id: int, payload: DatasetCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    obj = Dataset(project_id=project_id, **payload.model_dump())
    db.add(obj); db.commit(); db.refresh(obj)
    return obj


@router.get("/datasets", response_model=list[DatasetResponse])
def list_datasets(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    return list(db.scalars(select(Dataset).where(Dataset.project_id == project_id).order_by(Dataset.id.desc())))


@router.post("/annotators", response_model=AnnotatorResponse, status_code=201)
def create_annotator(project_id: int, payload: AnnotatorCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    obj = Annotator(project_id=project_id, **payload.model_dump())
    db.add(obj); db.commit(); db.refresh(obj)
    return obj


@router.get("/annotators", response_model=list[AnnotatorResponse])
def list_annotators(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    return list(db.scalars(select(Annotator).where(Annotator.project_id == project_id).order_by(Annotator.id.desc())))


@router.post("/models", response_model=ModelResponse, status_code=201)
def create_model(project_id: int, payload: ModelCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)

    existing = db.scalars(select(ModelRegistry).join(Project).where(Project.user_id == user.id, ModelRegistry.name == payload.name)).first()
    if existing:
        raise HTTPException(status_code=400, detail="A model with this name already exists in this project.")
    obj = ModelRegistry(project_id=project_id, **payload.model_dump())
    db.add(obj); db.commit(); db.refresh(obj)
    return obj


@router.get("/models", response_model=list[ModelResponse])
def list_models(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    return list(db.scalars(select(ModelRegistry).join(Project).where(Project.user_id == user.id).options(selectinload(ModelRegistry.checkpoints)).order_by(ModelRegistry.id.desc())))


@router.get("/annotation-files", response_model=list[AnnotationFileResponse])
def list_annotation_files(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    return list(db.scalars(select(AnnotationFile).where(AnnotationFile.project_id == project_id).order_by(AnnotationFile.id.desc())))

@router.delete("/models/{model_id}", status_code=204)
def delete_model(project_id: int, model_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    obj = db.get(ModelRegistry, model_id)
    if not obj or obj.project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Also delete associated checkpoints
    for cp in obj.checkpoints:
        import os
        if os.path.exists(cp.file_path):
            try:
                os.remove(cp.file_path)
            except:
                pass
        db.delete(cp)
    
    db.delete(obj)
    db.commit()
    return None
