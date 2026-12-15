"""Public event intake. One endpoint, whitelisted names, 204 always."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.growth import EventIn
from app.services import analytics as service
from app.services.visitors import client_ip

router = APIRouter()


@router.post("/events", status_code=204)
def create_event(payload: EventIn, request: Request, db: Session = Depends(get_db)):
    # The service repeats this check; doing it here keeps admin/API traffic from
    # even reaching the writer.
    if not service.path_allowed(payload.path.split("?")[0]):
        return Response(status_code=204)
    service.record_event(
        db,
        name=payload.name,
        path=payload.path,
        referrer=payload.referrer,
        utm=payload.utm,
        metadata=payload.metadata,
        ip=client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
        session_id=payload.session_id,
    )
    return Response(status_code=204)
