from pathlib import Path
import shutil
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_owned_project
from app.core.config import settings
from app.core.database import get_db
from app.models.project import Project
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectResponse
router=APIRouter(prefix="/projects",tags=["Projects"])
@router.post("",response_model=ProjectResponse,status_code=201)
def create_project(payload:ProjectCreate,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    p=Project(user_id=user.id,name=payload.name,description=payload.description,pipeline_type=payload.pipeline_type);db.add(p);db.commit();db.refresh(p);return p
@router.get("",response_model=list[ProjectResponse])
def list_projects(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return list(db.scalars(select(Project).where(Project.user_id==user.id).order_by(Project.id.desc())))
@router.get("/{project_id}",response_model=ProjectResponse)
def get_project(project_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)): return get_owned_project(project_id,user,db)
@router.delete("/{project_id}",status_code=204)
def delete_project(project_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    p=get_owned_project(project_id,user,db)
    db.delete(p)
    db.commit()
    storage_dir = Path(settings.storage_dir) / str(project_id)
    if storage_dir.exists():
        shutil.rmtree(storage_dir, ignore_errors=True)
    return None
