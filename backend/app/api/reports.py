from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.schemas.report import ReportIn
from app.services import report_service as svc

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def list_(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.list_reports(db, user)


@router.post("", status_code=201)
def create(body: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.create(db, user, body)


@router.get("/{report_id}")
def get(report_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.get(db, user, report_id)


@router.delete("/{report_id}", status_code=204)
def delete(report_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete(db, user, report_id)


@router.get("/{report_id}/export.csv")
def export_csv(report_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return Response(svc.export_csv(db, user, report_id), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="quantlab-report-{report_id}.csv"'})


@router.get("/{report_id}/export.pdf")
def export_pdf(report_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return Response(svc.export_pdf(db, user, report_id), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="quantlab-report-{report_id}.pdf"'})
