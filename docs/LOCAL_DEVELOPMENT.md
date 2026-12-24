# Local Development — React + FastAPI

## 1. New local application

The primary AVYRA development interface is moving to a local React frontend and FastAPI backend.

| Component | Local URL | Purpose |
|---|---|---|
| React + Vite | http://127.0.0.1:5173 | Student workspace |
| FastAPI | http://127.0.0.1:8000 | Backend REST API |
| OpenAPI / Swagger | http://127.0.0.1:8000/docs | Interactive API reference |
| ReDoc | http://127.0.0.1:8000/redoc | API documentation |
| Project database | data/avyra.db | Research-project records |
| Legacy literature database | data/litreview.db | Existing paper/search history |

The API and frontend bind to loopback by default. This is a local single-user development setup, not a production deployment or an authenticated multi-user service.

## 2. Requirements

- Python 3.11+
- Node.js 20+ and npm
- Git
- Internet connection for installing packages and using configured external scholarly/LLM providers

## 3. Start on Linux/macOS

From the repository root:

~~~bash
chmod +x dev.sh scripts/dev.sh
./dev.sh
~~~

The script creates a Python virtual environment, installs the project and development dependencies, applies Alembic migrations, installs frontend dependencies, then starts the API and frontend.

Open http://127.0.0.1:5173.

Stop the processes with Ctrl+C in the terminal running the script.

## 4. Start on Windows PowerShell

From the repository root:

~~~powershell
.\dev.ps1
~~~

The script installs Python dependencies, applies migrations, installs npm packages, and opens separate PowerShell windows for the backend and frontend.

Open http://127.0.0.1:5173. Stop both server windows when finished.

If PowerShell blocks local scripts, use the appropriate user-level execution policy permitted by your environment; do not disable system security policy globally.

## 5. Manual startup

### Backend terminal

~~~bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic -c backend/alembic.ini upgrade head
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
~~~

### Frontend terminal

~~~bash
cd frontend
npm install
npm run dev
~~~

## 6. Configuration

Copy frontend/.env.example to frontend/.env if a non-default API URL is needed. The default frontend URL is http://127.0.0.1:8000/api/v1.

Backend configuration is read from the root .env file:

| Variable | Default | Purpose |
|---|---|---|
| AVYRA_DATABASE_URL | data/avyra.db | SQLAlchemy database URL |
| AVYRA_DATA_DIR | data/ | Local application data directory |
| AVYRA_PROFILES_DIR | profiles/ | Academic-profile JSON directory |
| AVYRA_CORS_ORIGINS | localhost/127.0.0.1:5173 | Allowed local browser origins |

Do not put LLM secrets in frontend/.env. Vite variables prefixed with VITE_ are visible to the browser. Provider keys belong only in the backend root .env.

### AI Gateway setup

Copy the root environment template and generate a master key for BYOK encryption:

~~~bash
cp .env.example .env
python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
~~~

Paste the generated value into `AVYRA_CREDENTIALS_MASTER_KEY` in the root `.env`. Never commit or share this value. Back it up in a secure password manager or secret store; losing it makes existing BYOK keys unreadable.

Optional operator-managed keys use `AVYRA_OPENAI_API_KEY`, `AVYRA_ANTHROPIC_API_KEY`, and `AVYRA_GEMINI_API_KEY`. These are backend-only. Restart the backend after changing the root `.env`.

Ollama must be running locally. The local MVP only accepts loopback URLs (`localhost`, `127.0.0.1`, or `::1`). It does not require an API key.

Use **AI Settings** in the application sidebar to add/test connections and discover models. Cloud generation is disabled by default. Enabling cloud processing is a separate user decision; each cloud request requires confirmation while the confirmation policy is on.

The current owner scope is the local installation (`owner_id=local`). It is not per-student credential isolation. Do not expose the current local API to the public internet.


## 7. First API endpoints

- GET /api/v1/health — API and database connectivity.
- GET /api/v1/academic-profiles — available academic profiles.
- GET /api/v1/academic-profiles/{profile_id} — complete profile configuration.
- POST /api/v1/projects — create a research project.
- GET /api/v1/projects — list saved research projects.
- GET /api/v1/projects/{project_id} — retrieve one project.
- PATCH /api/v1/projects/{project_id} — update title, description, or student context.

Project creation defaults to the Fisika Elektronika dan Instrumentasi academic profile and the discovery stage, so a student can start without an existing title.

## 8. Database separation during migration

The new API creates data/avyra.db for research projects. The legacy Streamlit literature MVP continues to use data/litreview.db.

This separation is intentional for the first migration. Do not delete either file. Later work will add project-to-paper links and expose the existing literature features through API service adapters. A future migration can consolidate data after compatibility tests exist.

## 9. Legacy Streamlit application

The original Streamlit application remains available during migration:

~~~bash
streamlit run app.py
~~~

It is a compatibility interface for the previous literature workflow. The new React app is the primary frontend direction. Do not remove the Streamlit code until its use cases have API-backed replacements and regression coverage.

## 10. Development checks

~~~bash
python -m compileall -q backend litreview tests
pytest -q
ruff check .
cd frontend
npm run build
~~~
