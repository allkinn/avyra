# AVYRA REST API Contract — v1

Base URL: http://127.0.0.1:8000/api/v1. Local single-user development API; no authentication yet.

## Existing endpoints
- GET /health
- GET /academic-profiles
- GET /academic-profiles/{profile_id}
- POST /projects — create project; title defaults to Riset Baru.
- GET /projects
- GET /projects/{project_id}
- PATCH /projects/{project_id} — update title, description, topic brief, student context.

## Guided discovery
- GET /projects/{project_id}/discovery — read saved conversation; creates first assistant prompt if missing.
- POST /projects/{project_id}/discovery/messages — save a student answer and return the next guided question.

Fields captured: interests, skills, method preference, facilities/access, budget, timeline, constraints. Current implementation is deterministic and does not yet perform LLM interpretation or topic recommendation.

## Supervisor loop
- POST /projects/{project_id}/submit-to-supervisor — save topic brief; set awaiting_supervisor.
- GET /projects/{project_id}/supervisor-reviews — list review rounds.
- POST /projects/{project_id}/supervisor-reviews — record supervisor feedback and student-reported decision changes_requested or approved.
- POST /projects/{project_id}/supervisor-reviews/{review_id}/resubmit — record revision summary and return to awaiting_supervisor.
- POST /projects/{project_id}/start-proposal — unlock only after recorded approval.

The application records what the student reports from a real consultation. It does not contact the supervisor or independently verify approval. Local project, conversation, and review data is stored in data/avyra.db; data/litreview.db is untouched.
