text = open("backend/app/api/routes/resources.py").read()
import re

if "from app.models.project import Project" not in text:
    text = text.replace("from app.models.user import User", "from app.models.user import User\nfrom app.models.project import Project")

# 1. Update list_models
old_list = "return list(db.scalars(select(ModelRegistry).where(ModelRegistry.project_id == project_id).options(selectinload(ModelRegistry.checkpoints)).order_by(ModelRegistry.id.desc())))"
new_list = "return list(db.scalars(select(ModelRegistry).join(Project).where(Project.owner_id == user.id).options(selectinload(ModelRegistry.checkpoints)).order_by(ModelRegistry.id.desc())))"
text = text.replace(old_list, new_list)

# 2. Update create_model unique check
old_check = "existing = db.scalars(select(ModelRegistry).where(ModelRegistry.project_id == project_id, ModelRegistry.name == payload.name)).first()"
new_check = "existing = db.scalars(select(ModelRegistry).join(Project).where(Project.owner_id == user.id, ModelRegistry.name == payload.name)).first()"
text = text.replace(old_check, new_check)

open("backend/app/api/routes/resources.py", "w").write(text)
