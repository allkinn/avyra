from pydantic import ValidationError
from backend.app.api.v1.routes.ai import GenerateRequest, GenerateMessage, generate_text
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.schemas.discovery import DiscoveryMessageCreate, DiscoveryState
from backend.app.services.discovery import add_message, get_state, revisit

router = APIRouter(prefix="/projects/{project_id}/discovery", tags=["guided discovery"])


@router.get("", response_model=DiscoveryState)
def read_discovery(project_id: str, db: Session = Depends(get_db)) -> dict:
    try:
        return get_state(db, project_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/messages", response_model=DiscoveryState)
def send_discovery_message(
    project_id: str, payload: DiscoveryMessageCreate, db: Session = Depends(get_db)
) -> dict:
    try:

        def generate(instruction, prompt):
            return generate_text(
                GenerateRequest(
                    project_id=project_id,
                    agent_key="discovery",
                    system_instruction=instruction,
                    messages=[GenerateMessage(role="user", content=prompt)],
                    confirm_cloud_data_transfer=payload.confirm_cloud_data_transfer,
                    max_output_tokens=700,
                ),
                db,
            )["content"]

        return add_message(
            db,
            project_id,
            payload.content,
            generate=generate if payload.use_ai else None,
            expected_field=payload.expected_field,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=502,
            detail="Respons AI tidak sesuai format. Coba lagi atau gunakan panduan lokal.",
        ) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/revisit/{field}", response_model=DiscoveryState)
def revisit_answer(project_id: str, field: str, db: Session = Depends(get_db)) -> dict:
    try:
        return revisit(db, project_id, field)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
