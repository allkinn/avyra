# Development Guide

## Primary local application

The new primary development stack is React + TypeScript + Vite for the frontend and FastAPI for the backend. Follow [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md).

From the repository root:

~~~bash
./dev.sh
~~~

The frontend runs at http://127.0.0.1:5173, the API at http://127.0.0.1:8000, and API documentation at http://127.0.0.1:8000/docs.

## Manual checks

~~~bash
python -m compileall -q backend litreview tests
pytest -q
ruff check .
cd frontend
npm run build
~~~

## Code organization

- Keep UI rendering and state in frontend/.
- Keep HTTP routing and request/response schemas in backend/app/api and backend/app/schemas.
- Keep domain/application behavior outside FastAPI route functions.
- Keep persistence in repositories/database modules; do not put SQL in React.
- Keep scholarly provider parsing in litreview/sources.py until it is moved behind backend service adapters.
- Keep scoring calculations deterministic and testable outside the UI.
- Do not send user documents to cloud services without an explicit user action and disclosure.
- Never log raw request URLs or request headers that may contain API credentials.
- Add regression tests for API endpoints, database migrations, document import, and export bugs.

## API conventions

- All application endpoints are versioned under /api/v1.
- Validate request and response payloads with Pydantic.
- Use explicit HTTP status codes and stable error messages.
- Keep the development server bound to loopback by default.
- Never expose provider credentials through VITE_* variables.
- Domain transitions will be controlled by application/workflow commands, not arbitrary project PATCH fields.

## Adding a scholarly provider

1. Implement an adapter returning the common paper record fields.
2. Preserve provider name and source identifier.
3. Normalize DOI values and publication dates.
4. Apply rate limits and finite timeouts.
5. Sanitize errors; never include request headers or API keys.
6. Add mocked tests for response parsing and failure behavior.

## Database compatibility

The legacy literature database remains data/litreview.db. The new application database is data/avyra.db. They are intentionally separate during the first migration.

Use Alembic migrations for the new project database. Never reset a user's database during normal startup. Any future consolidation of literature and project data must have a backup and a tested migration path.

The previous Streamlit interface remains available through streamlit run app.py during the transition. Do not remove it until its use cases have API-backed replacements and regression coverage.
