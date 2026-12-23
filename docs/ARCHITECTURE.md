# AVYRA Architecture

## 1. Product architecture

AVYRA is moving from a Streamlit literature-research interface to a local-first web application:

- React + TypeScript + Vite provide the browser frontend.
- FastAPI exposes versioned REST endpoints.
- Pydantic validates API input and output.
- SQLAlchemy manages application persistence.
- Alembic manages schema migrations.
- SQLite stores local research projects and workflow state.
- Python specialist services will reuse the existing literature and document-processing modules.
- LLM provider calls remain on the backend; credentials are never exposed to the browser.

The initial deployment is a single-user local development environment bound to 127.0.0.1. Authentication, multi-user access, and remote deployment are not part of this first migration.

## 2. Current repository state

### New web application

| Layer | Location | Responsibility |
|---|---|---|
| Frontend | frontend/ | Student workspace, project list, profile context |
| API | backend/app/api/v1/ | HTTP routes and versioning |
| Schemas | backend/app/schemas/ | Pydantic request/response models |
| Models | backend/app/models/ | SQLAlchemy application entities |
| Services | backend/app/services/ | Academic-profile loading and future application services |
| Database | backend/app/core/database.py | SQLAlchemy engine and session dependency |
| Migrations | backend/migrations/ | Alembic schema evolution |

### Existing literature engine

The litreview package remains in place:

| Module | Responsibility |
|---|---|
| analyzer.py | Heuristic and optional LLM-assisted research profile extraction |
| config.py | Research clusters, scoring weights, date window |
| db.py | Legacy literature SQLite schema and persistence |
| document.py | PDF/DOCX/TXT extraction and page-aware PDF text |
| exporters.py | XLSX, CSV, BibTeX serialization |
| llm.py | OpenAI-compatible JSON Chat Completions client |
| paper_analysis.py | Full-text analysis and evidence orchestration |
| scoring.py | Relevance scoring and evidence-quote verification |
| sources.py | OpenAlex, Crossref, Semantic Scholar adapters |

The old app.py remains the compatibility Streamlit UI. It is not the primary frontend for new features.

## 3. Runtime flow

~~~mermaid
flowchart TD
    B[Browser] --> F[React + Vite]
    F -->|HTTP JSON /api/v1| A[FastAPI]
    A --> S[Pydantic Schemas]
    S --> U[Application Services]
    U --> R[SQLAlchemy Repositories / Models]
    R --> D[(data/avyra.db)]
    U --> P[Academic Profile JSON]
    U --> L[Legacy Literature Services]
    L --> LD[(data/litreview.db)]
    U --> X[Backend-only LLM and Scholarly Providers]
~~~

The frontend does not read SQLite, local files, or provider credentials directly. It only calls the backend API.

## 4. API surface implemented in the first vertical slice

- GET /api/v1/health — API and database connectivity.
- GET /api/v1/academic-profiles — available academic-profile summaries.
- GET /api/v1/academic-profiles/{profile_id} — complete academic-profile configuration.
- POST /api/v1/projects — create a project, defaulting to the discovery stage.
- GET /api/v1/projects — list persisted projects.
- GET /api/v1/projects/{project_id} — retrieve a project.
- PATCH /api/v1/projects/{project_id} — update title, description, or student context.

The first frontend dashboard consumes these endpoints to show API status, the Unhas pilot profile, and saved projects.

## 5. Data separation and migration

The new web application uses data/avyra.db. The legacy literature engine continues to use data/litreview.db.

This is deliberate: the first API rollout must not rewrite or risk existing student literature records. The next migration phase will expose literature search and paper analysis through backend services, then add project-to-paper relations. A consolidation migration should happen only after backup, compatibility tests, and an explicit migration plan exist.

## 6. Target agent architecture

The future research-supervisor workflow will be a modular monolith with one deterministic orchestrator and bounded specialist services:

1. Discovery Agent — interests, skills, resources, and constraints.
2. Research Agent — scholarly search and evidence summaries.
3. Topic Validator — relevance, feasibility, and qualified gap assessment.
4. Methodology Agent — design, data, instruments, analysis, validation, ethics, and safety.
5. Proposal Writer — section drafts from confirmed decisions and verified sources.
6. Academic Reviewer — general and program-specific rubric findings.
7. Citation Auditor — source, DOI, in-text citation, and bibliography checks.
8. Revision Agent — revision tasks and resolution tracking.

Every agent must return validated structured output and source identifiers. Student approval is required for consequential decisions. The new API does not yet expose these agent workflows; they will be implemented after the local API/project foundation is stable.

## 7. Local security boundary

- Bind frontend and backend to loopback by default.
- Restrict CORS to local frontend origins by default.
- Keep LLM and scholarly API credentials in backend environment configuration.
- Never put secrets in VITE_* variables.
- Exclude .env, database files, local uploads, PDFs, and generated exports from Git.
- Require explicit user action before sending proposal or paper contents to cloud LLM providers.
- Treat uploaded documents and retrieved paper content as untrusted data, not executable agent instructions.

See [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md), [API_CONTRACT.md](API_CONTRACT.md), and [SECURITY.md](SECURITY.md).
