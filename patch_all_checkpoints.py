import os, glob

for file_path in glob.glob("backend/app/api/routes/*.py"):
    text = open(file_path).read()
    
    # tasks.py line 157
    text = text.replace("ModelCheckpoint.project_id == task.project_id, ", "")
    
    # prediction.py line 25
    text = text.replace("ModelCheckpoint.project_id==project_id,", "")
    
    # uploads.py line 219
    text = text.replace("ModelCheckpoint.project_id == project_id, ", "")
    
    open(file_path, "w").write(text)
