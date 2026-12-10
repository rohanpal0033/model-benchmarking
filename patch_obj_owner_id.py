text = open("backend/app/api/routes/resources.py").read()
text = text.replace("obj.project.owner_id", "obj.project.user_id")
open("backend/app/api/routes/resources.py", "w").write(text)
