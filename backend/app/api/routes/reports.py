from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.config import settings
from app.core.database import get_db
from app.models.comparison import Comparison, Report
from app.models.user import User
from app.services.reporting import create_csv, create_excel, create_pdf

router = APIRouter(prefix="/projects/{project_id}/reports", tags=["Reports"])


@router.post("/{comparison_id}/{report_type}")
def generate_report(
    project_id: int,
    comparison_id: int,
    report_type: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)

    if report_type not in {"csv", "xlsx", "pdf"}:
        raise HTTPException(status_code=400, detail="report_type must be csv, xlsx or pdf")

    comp = db.get(Comparison, comparison_id)
    if not comp or comp.project_id != project_id:
        raise HTTPException(status_code=404, detail="Comparison not found")
    if comp.status != "completed" or not comp.summary_json:
        raise HTTPException(status_code=409, detail="Comparison is not completed")

    report_dir = Path(settings.storage_dir) / str(project_id) / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)

    path = report_dir / f"comparison_{comparison_id}.{report_type}"
    if report_type == "csv":
        create_csv(comp.summary_json, str(path))
    elif report_type == "xlsx":
        create_excel(comp.summary_json, str(path))
    else:
        create_pdf(comp.summary_json, str(path))

    report = Report(
        comparison_id=comparison_id,
        report_type=report_type,
        file_path=str(path),
    )
    db.add(report)
    db.commit()

    return {"report_id": report.id, "path": str(path), "type": report_type}


@router.get("/{comparison_id}/{report_id}/download")
def download_report(
    project_id: int,
    comparison_id: int,
    report_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)
    report = db.get(Report, report_id)
    if not report or report.comparison_id != comparison_id:
        raise HTTPException(status_code=404, detail="Report not found")
    if not Path(report.file_path).exists():
        raise HTTPException(status_code=404, detail="Report file missing")

    return FileResponse(
        report.file_path,
        filename=Path(report.file_path).name,
        media_type="application/octet-stream",
    )
