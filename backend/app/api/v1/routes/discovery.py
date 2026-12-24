from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.schemas.discovery import DiscoveryMessageCreate, DiscoveryState
from backend.app.services.discovery import add_message, get_state

router = APIRouter(prefix="/projects/{project_id}/discovery", tags=["guided discovery"])

@router.get("", response_model=DiscoveryState)
def read_discovery(project_id: str, db: Session = Depends(get_db)) -> dict:
    try:
        return get_state(db, project_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@router.post("/messages", response_model=DiscoveryState)
def send_discovery_message(project_id: str, payload: DiscoveryMessageCreate, db: Session = Depends(get_db)) -> dict:
    try:
        return add_message(db, project_id, payload.content)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
