text = open("backend/app/api/routes/resources.py").read()

old_delete = """    if not obj or obj.project_id != project_id:
        raise HTTPException(status_code=404, detail="Model not found")"""

new_delete = """    if not obj or obj.project.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Model not found")"""

text = text.replace(old_delete, new_delete)
open("backend/app/api/routes/resources.py", "w").write(text)
