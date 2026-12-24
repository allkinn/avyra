# AVYRA REST API Contract — v1

Base URL: http://127.0.0.1:8000/api/v1. The initial API is local single-user development without authentication.

## System and existing research workflow

- GET /health
- GET /academic-profiles
- GET /academic-profiles/{profile_id}
- POST /projects
- GET /projects
- GET /projects/{project_id}
- PATCH /projects/{project_id}
- GET /projects/{project_id}/discovery
- POST /projects/{project_id}/discovery/messages
- POST /projects/{project_id}/submit-to-supervisor
- GET /projects/{project_id}/supervisor-reviews
- POST /projects/{project_id}/supervisor-reviews
- POST /projects/{project_id}/supervisor-reviews/{review_id}/resubmit
- POST /projects/{project_id}/start-proposal

## AI Gateway

All AI endpoints are under `/ai`:

- GET /ai/providers — provider capabilities and operator-key availability.
- GET /ai/connections — connection metadata, excluding all secrets.
- POST /ai/connections — add managed, BYOK, or local Ollama connection.
- POST /ai/connections/{id}/test — validate provider access and discover models.
- DELETE /ai/connections/{id} — remove a connection and clear assignments.
- GET /ai/models — discovered model catalogue.
- GET /ai/preferences — global mode, defaults, privacy and budget preferences.
- PATCH /ai/preferences — update preferences.
- GET /ai/assignments — per-agent model routing.
- PUT /ai/assignments/{agent_key} — inherit global selection or pin a model.
- GET /ai/usage — recent token and latency metadata.
- GET /ai/ollama/status — local Ollama status.
- GET /ai/ollama/models — local model list.
- POST /ai/generate — provider-neutral, non-streaming text generation.

Cloud generation is blocked until cloud processing is enabled in preferences. While `ask_before_cloud` is true, each cloud request also requires `confirm_cloud_data_transfer=true`. Local Only rejects cloud connections. No automatic fallback occurs.

BYOK requires `AVYRA_CREDENTIALS_MASTER_KEY` and is encrypted in the backend. Operator keys come from backend environment variables. Local Ollama connections are restricted to loopback addresses in the local MVP.

The app has no authentication yet and fixes the owner scope to `local`. Do not expose it as a multi-user SaaS until authentication and ownership isolation exist.
