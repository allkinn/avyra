from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app.models.supervisor_review import SupervisorReview

def list_reviews(db: Session, project_id: str) -> list[dict]:
    rows = db.scalars(select(SupervisorReview).where(SupervisorReview.project_id == project_id).order_by(SupervisorReview.round_number.asc())).all()
    return [{"id":x.id,"round_number":x.round_number,"feedback_text":x.feedback_text,"decision":x.decision,"status":x.status,"revision_summary":x.revision_summary,"created_at":x.created_at,"resubmitted_at":x.resubmitted_at} for x in rows]
