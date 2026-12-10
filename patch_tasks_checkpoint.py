text = open("backend/app/api/routes/tasks.py").read()

old_query = "checkpoint = db.query(ModelCheckpoint).filter(ModelCheckpoint.project_id == task.project_id, ModelCheckpoint.model_id == p.participant_id).first()"
new_query = "checkpoint = db.query(ModelCheckpoint).filter(ModelCheckpoint.model_id == p.participant_id).first()"

text = text.replace(old_query, new_query)
open("backend/app/api/routes/tasks.py", "w").write(text)
