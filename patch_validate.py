text = open("backend/app/api/routes/tasks.py").read()

old_loop = """    for p in ps:
        obj = db.get(Annotator, p.participant_id) if p.participant_type == "human" else db.get(ModelRegistry, p.participant_id)
        if not obj or obj.project_id != project_id:
            raise HTTPException(400, f"Invalid {p.participant_type} participant {p.participant_id}")"""

new_loop = """    for p in ps:
        if p.participant_type == "human":
            obj = db.get(Annotator, p.participant_id)
            if not obj or obj.project_id != project_id:
                raise HTTPException(400, f"Invalid human participant {p.participant_id}")
        else:
            obj = db.get(ModelRegistry, p.participant_id)
            if not obj or obj.project.user_id != dataset.project.user_id:
                raise HTTPException(400, f"Invalid model participant {p.participant_id}")"""

text = text.replace(old_loop, new_loop)
open("backend/app/api/routes/tasks.py", "w").write(text)
