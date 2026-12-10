from pathlib import Path
from uuid import uuid4
import json
from fastapi import APIRouter,Depends,File,HTTPException,UploadFile
from sqlalchemy.orm import Session
from app.api.deps import get_current_user,get_owned_project
from app.core.config import settings
from app.core.database import get_db
from app.models.model_registry import ModelRegistry
from app.models.model_checkpoint import ModelCheckpoint
from app.models.user import User
from app.services.mvm_benchmark import runner
router=APIRouter(prefix="/projects/{project_id}/prediction",tags=["Prediction API"])
def selected(project_id):
 p=Path(settings.storage_dir)/str(project_id)/"production"/"selected_model.json";return json.loads(p.read_text()) if p.exists() else None
@router.get("")
@router.get("/best-model")
def get_selected(project_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
 get_owned_project(project_id,user,db);d=selected(project_id)
 if not d:raise HTTPException(404,"No benchmark winner has been selected")
 return d
@router.post("")
async def predict(project_id:int,file:UploadFile=File(...),user:User=Depends(get_current_user),db:Session=Depends(get_db)):
 get_owned_project(project_id,user,db);d=selected(project_id)
 if not d:raise HTTPException(409,"Run a completed Model vs Model benchmark first")
 model=db.get(ModelRegistry,int(d["model_id"]));cp=db.query(ModelCheckpoint).filter(ModelCheckpoint.model_id==model.id).first() if model else None
 if not model or not cp:raise HTTPException(404,"Selected model checkpoint is unavailable")
 ext=Path(file.filename or "input.mp4").suffix.lower()
 if ext not in {".mp4",".mov",".avi",".mkv"}:raise HTTPException(400,"Prediction API accepts a video clip")
 fname=Path(file.filename or "input.mp4").name
 root=Path(settings.storage_dir)/str(project_id)/"prediction_requests"/uuid4().hex;v=root/"video";o=root/"output";v.mkdir(parents=True);o.mkdir();(v/fname).write_bytes(await file.read())
 try:
  runner(cp.file_path,v,o,settings.benchmark_device);files=list(o.glob("*.json"));
  if not files:raise RuntimeError("Runner produced no JSON")
  return {**json.loads(files[0].read_text()),"model":model.name,"model_id":model.id,"model_version":model.version}
 except Exception as e:raise HTTPException(500,str(e)) from e
