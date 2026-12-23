from pydantic import BaseModel


class AcademicProfileSummary(BaseModel):
    profile_id: str
    display_name: str
    profile_version: str
    profile_status: str
    institution: str | None = None
    faculty: str | None = None
    formal_program_name: str | None = None
    profile_scope: str | None = None
