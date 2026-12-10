text = open("backend/app/api/routes/resources.py").read()

import re

# 1. Unique name check in create_model
create_model_new = """from fastapi import HTTPException

@router.post("/datasets"
"""
# Wait, let's just insert the unique check directly.
check = """
    existing = db.scalars(select(ModelRegistry).where(ModelRegistry.project_id == project_id, ModelRegistry.name == payload.name)).first()
    if existing:
        raise HTTPException(status_code=400, detail="A model with this name already exists in this project.")
    obj = ModelRegistry(project_id=project_id, **payload.model_dump())"""
text = re.sub(r'    obj = ModelRegistry\(project_id=project_id, \*\*payload\.model_dump\(\)\)', check, text)

# 2. Add delete model endpoint
delete_endpoint = """
@router.delete("/models/{model_id}", status_code=204)
def delete_model(project_id: int, model_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_owned_project(project_id, user, db)
    obj = db.get(ModelRegistry, model_id)
    if not obj or obj.project_id != project_id:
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
"""
text = text + delete_endpoint
open("backend/app/api/routes/resources.py", "w").write(text)
