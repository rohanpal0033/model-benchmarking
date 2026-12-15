from pathlib import Path
import re
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_owned_project
from app.core.config import settings
from app.core.database import get_db
from app.models.task import BenchmarkTask
from app.models.user import User
from app.services.reporting import create_csv, create_excel, create_pdf

router=APIRouter(prefix="/projects/{project_id}/task-reports",tags=["Task Reports"])

def _report_file(project_id:int, task:BenchmarkTask, report_type:str) -> Path:
    d=Path(settings.storage_dir)/str(project_id)/"task_reports"
    d.mkdir(parents=True,exist_ok=True)
    stem=f"task_{task.id}_{re.sub(r'[^A-Za-z0-9._-]+', '_', task.name).strip('_')[:80]}"
    return d/f"{stem}.{report_type}"

@router.post("/{task_id}/{report_type}")
def generate(project_id:int,task_id:int,report_type:str,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    get_owned_project(project_id,user,db); task=db.get(BenchmarkTask,task_id)
    if not task or task.project_id!=project_id: raise HTTPException(404,"Task not found")
    if report_type not in {"csv","xlsx","pdf"}: raise HTTPException(400,"report_type must be csv, xlsx or pdf")
    if task.status!="completed" or not task.summary_json: raise HTTPException(409,"Task is not completed")
    path=_report_file(project_id,task,report_type)
    if report_type=="csv": create_csv(task.summary_json,str(path))
    elif report_type=="xlsx": create_excel(task.summary_json,str(path))
    else: create_pdf(task.summary_json,str(path))
    return {"path":str(path),"type":report_type,"task_id":task.id}
@router.get("/{task_id}/{report_type}/download")
def download(project_id:int,task_id:int,report_type:str,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    get_owned_project(project_id,user,db); task=db.get(BenchmarkTask,task_id)
    if not task or task.project_id!=project_id: raise HTTPException(404,"Task not found")
    path=_report_file(project_id,task,report_type)
    if not path.exists(): raise HTTPException(404,"Report not generated")
    return FileResponse(path,filename=path.name)
