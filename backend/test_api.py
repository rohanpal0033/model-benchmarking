from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.models.user import User

client = TestClient(app)
# Override dependency to auth
def override_get_current_user():
    db = SessionLocal()
    return db.query(User).first()

from app.api.deps import get_current_user
app.dependency_overrides[get_current_user] = override_get_current_user

# Get projects
resp = client.get("/projects")
pid = resp.json()[0]["id"]
resp = client.get(f"/projects/{pid}/models")
print(resp.json())
