text = open("backend/app/api/routes/resources.py").read()
text = text.replace("Project.owner_id", "Project.user_id")
open("backend/app/api/routes/resources.py", "w").write(text)
