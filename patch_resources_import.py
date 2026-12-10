text = open("backend/app/api/routes/resources.py").read()
if "from fastapi import APIRouter, Depends, HTTPException" not in text:
    text = text.replace("from fastapi import APIRouter, Depends", "from fastapi import APIRouter, Depends, HTTPException")
open("backend/app/api/routes/resources.py", "w").write(text)
