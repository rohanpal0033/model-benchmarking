from app.core.database import SessionLocal
from app.models.task import BenchmarkTask
db = SessionLocal()
for task in db.query(BenchmarkTask).filter(BenchmarkTask.status == "running").all():
    task.status = "failed"
    task.error_message = "Stale task reset"
db.commit()
