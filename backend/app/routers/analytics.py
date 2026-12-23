"""Interview Analytics endpoints (ROADMAP Phase 9)."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from .. import analytics
from ..database import get_db
from ..models import User
from ..security import get_current_user

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _validate_days(days: int) -> int:
    if days not in (0, 30, 90):
        raise HTTPException(status_code=422, detail="days must be 0, 30 or 90")
    return days


@router.get("")
def get_analytics(
    days: int = Query(default=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return analytics.build_analytics(db, current_user.id, _validate_days(days))


@router.get("/report.pdf")
def download_report(
    days: int = Query(default=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = analytics.build_analytics(db, current_user.id, _validate_days(days))
    return Response(
        content=analytics.build_pdf_report(data, current_user.name),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="interview-analytics.pdf"'
        },
    )
