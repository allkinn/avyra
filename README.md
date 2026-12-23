<div align="center">
  <img src="assets/avyra-wordmark.svg" alt="AVYRA — Autonomous Research Intelligence" width="520" />
  <h3>From confusion to a defensible research proposal.</h3>
  <p>Your AI Research Supervisor — a guided research journey for university students.</p>
</div>

<p align="center">
  <img src="https://img.shields.io/badge/status-active%20development-62E6D0?style=flat" alt="Active development" />
  <img src="https://img.shields.io/badge/python-3.11%2B-8AA9FF?style=flat&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-61DAFB?style=flat&logo=react&logoColor=black" alt="React and TypeScript" />
  <img src="https://img.shields.io/badge/backend-FastAPI-009688?style=flat&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/database-SQLite-003B57?style=flat&logo=sqlite&logoColor=white" alt="SQLite" />
</p>

> **Product direction:** AVYRA is evolving from a literature-discovery tool into an AI Research Supervisor. The local React + FastAPI foundation is implemented; the full multi-agent thesis-supervisor workflow is still under development.

## Product vision

A student should not need to arrive with a finished research title. AVYRA starts with the student's interests, academic program, available resources, and constraints. It guides the student through topic exploration, problem formulation, research design, proposal drafting, and evidence-grounded review.

The first discipline pilot is **Fisika Elektronika dan Instrumentasi** in the campus context of **Program Studi Sarjana Fisika, FMIPA, Universitas Hasanuddin**. The discipline is not the formal program name. Its academic profile is a draft; the current department proposal template and proposal-stage rubric still need confirmation.

## Current application foundation

AVYRA now has a local web-application foundation:

| Component | Technology | Local URL |
|---|---|---|
| Frontend | React + TypeScript + Vite | http://127.0.0.1:5173 |
| Backend | FastAPI + Pydantic | http://127.0.0.1:8000 |
| API documentation | OpenAPI / Swagger | http://127.0.0.1:8000/docs |
| Application ORM | SQLAlchemy | Backend only |
| Migrations | Alembic | Backend only |
| Project database | SQLite | data/avyra.db |
| Legacy literature database | SQLite | data/litreview.db |

### Implemented in this first vertical slice

- Local React workspace dashboard with AVYRA visual identity.
- API connection and database health indicator.
- Academic-profile discovery and display for the Unhas Sarjana Fisika pilot.
- Research-project create, list, retrieve, and update endpoints.
- Project persistence in a new SQLite database with Alembic migrations.
- Ability to start a project without an existing research title.
- Local startup scripts for Linux/macOS and Windows PowerShell.
- Backend API tests and frontend production-build checks in GitHub Actions.

### Existing literature capabilities retained

The original litreview package and Streamlit interface remain available during migration:

- PDF, DOCX, and TXT research-brief extraction.
- Heuristic and optional LLM-assisted research profiling.
- Scholarly discovery through OpenAlex, Crossref, and Semantic Scholar.
- DOI/title deduplication and explainable relevance ranking.
- Paper library and search history.
- Imported-PDF analysis with page-quote verification.
- XLSX, CSV, and BibTeX export.

These literature functions are not yet all exposed through the new REST API. The next migration stage will wrap them as backend services without deleting the legacy implementation or database.

## Run AVYRA locally

### Requirements

- Python 3.11+
- Node.js 20+ and npm
- Git

### Linux / macOS

~~~bash
git clone https://github.com/allkinn/avyra.git
cd avyra
chmod +x dev.sh scripts/dev.sh
./dev.sh
~~~

### Windows PowerShell

~~~powershell
git clone https://github.com/allkinn/avyra.git
cd avyra
.\dev.ps1
~~~

The startup script installs dependencies, applies the project database migration, and starts the API and frontend.

Open **http://127.0.0.1:5173**.

API documentation is available at **http://127.0.0.1:8000/docs**.

For troubleshooting and manual startup, see [docs/LOCAL_DEVELOPMENT.md](docs/LOCAL_DEVELOPMENT.md).

## API endpoints available now

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/health | API and database status |
| GET | /api/v1/academic-profiles | List available academic profiles |
| GET | /api/v1/academic-profiles/{profile_id} | Read the complete profile |
| POST | /api/v1/projects | Create a research project |
| GET | /api/v1/projects | List saved projects |
| GET | /api/v1/projects/{project_id} | Retrieve one project |
| PATCH | /api/v1/projects/{project_id} | Update project title/context |

The API contract is documented in [docs/API_CONTRACT.md](docs/API_CONTRACT.md).

## Target student journey

1. **Discovery:** learn the student's interests, context, skills, resources, and constraints.
2. **Topic exploration:** propose research directions and explain the problems they address.
3. **Topic validation:** compare relevance, feasibility, evidence, data access, and supportable novelty.
4. **Problem formulation:** develop the background, research gap, scope, questions, and objectives.
5. **Research design:** align research approach, data, instruments, procedure, analysis, validation, ethics, and safety.
6. **Proposal builder:** draft the required sections using the verified program guide and sources.
7. **AI supervisor review:** critique the proposal with general academic and program-specific rubrics.
8. **Revision and readiness:** track findings, student decisions, and changes.

The complete agent workflow is a product target, not a claim that all agents are implemented today.

## Academic reference material

- [Unhas final-project guide mapping](docs/UNHAS_PEDOMAN_TUGAS_AKHIR_2023.md).
- [Anonymized student proposal example analysis](docs/PROPOSAL_SAMPLE_ANALYSIS_FISIKA_UNHAS.md).
- [Pilot academic profile](docs/PILOT_PROFILE_FISIKA_ELEKTRONIKA_INSTRUMENTASI.md).
- [Machine-readable profile](profiles/fisika-elektronika-instrumentasi.v1.json).

Official university/program rules take precedence over anonymized student examples. The public repository does not contain the original student PDFs or personal identifiers.

## Configuration and privacy

Copy .env.example to .env for backend provider configuration. The frontend may optionally use frontend/.env to change VITE_API_BASE_URL.

**Never put API keys in frontend variables.** VITE_* values are delivered to the browser. LLM and scholarly-provider credentials belong only in the backend environment.

By default, the application binds to loopback and stores project data in data/avyra.db. Legacy literature data remains in data/litreview.db. Both databases, uploaded files, and generated exports are excluded from Git.

See [docs/SECURITY.md](docs/SECURITY.md).

## Development checks

~~~bash
python -m compileall -q backend litreview tests
pytest -q
ruff check .
cd frontend
npm run build
~~~

GitHub Actions runs backend compilation, database migrations, tests, Ruff, and the frontend TypeScript/Vite production build.

## Architecture and roadmap

- [Architecture](docs/ARCHITECTURE.md)
- [Local development](docs/LOCAL_DEVELOPMENT.md)
- [REST API contract](docs/API_CONTRACT.md)
- [Agent workflow](docs/AGENT_WORKFLOW.md)
- [Implementation roadmap](docs/ROADMAP.md)
- [Scoring methodology](docs/SCORING_METHODOLOGY.md)

## Current limitations

- No authentication or multi-user access; local single-user development only.
- Discovery conversation and specialist agents are not yet exposed through the API.
- Literature search and paper analysis remain in the legacy package until service adapters are implemented.
- The approved Sarjana Fisika proposal template and proposal-stage rubric remain unverified.
- Frontend Literature and Proposal Studio sections are navigation placeholders in this first slice.
- Cloud LLM calls must be added behind explicit user consent and backend-only credentials.
