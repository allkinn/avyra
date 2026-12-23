<div align="center">
  <img src="assets/avyra-wordmark.svg" alt="AVYRA — Autonomous Research Intelligence" width="520" />
  <h3>From confusion to a defensible research proposal.</h3>
  <p>Your AI Research Supervisor — a guided research journey for university students.</p>
</div>

<p align="center">
  <img src="https://img.shields.io/badge/status-active%20development-62E6D0?style=flat" alt="Active development" />
  <img src="https://img.shields.io/badge/python-3.11%2B-8AA9FF?style=flat&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/interface-Streamlit-FF4B4B?style=flat&logo=streamlit&logoColor=white" alt="Streamlit" />
  <img src="https://img.shields.io/badge/storage-SQLite-003B57?style=flat&logo=sqlite&logoColor=white" alt="SQLite" />
</p>

> **Product direction:** AVYRA is evolving from a literature-discovery tool into an AI Research Supervisor that guides a student from an unclear interest to a reviewed proposal draft. The supervisor workflow described below is the product blueprint; it is not yet fully implemented.

## Product vision

A student should not need to arrive with a finished research title. AVYRA starts with the student's interests, academic program, available resources, and constraints. It guides the student through topic exploration, problem formulation, research design, proposal drafting, and evidence-grounded review.

The MVP is intentionally limited to one discipline pilot: **Fisika Elektronika dan Instrumentasi**. Its campus context is **Program Studi Sarjana Fisika, Fakultas Matematika dan Ilmu Pengetahuan Alam (FMIPA), Universitas Hasanuddin**. The selected discipline is not the formal program name. The official program site lists a Laboratorium Elektronika dan Instrumentasi and learning outcomes related to instrumentation, laboratory experiments, data interpretation, and scientific writing. The profile now maps the uploaded SK Rektor 10438/2023 final-thesis guide and the separate 2025 assessment rubric. The guide does not establish the Sarjana Fisika proposal format; the approved proposal template, proposal-stage rubric, and lab safety procedures remain to be confirmed.

The MVP outcome is a **draft proposal following the confirmed Sarjana Fisika proposal structure**, accompanied by a review report and a traceable revision list. Until the current department/faculty template is obtained, AVYRA must not claim that a generic Chapters I–III outline is the official Unhas format. The document is a working draft for student and supervisor discussion, not a guarantee of academic approval.

## Academic reference material

- [Unhas final-project writing guide mapping](docs/UNHAS_PEDOMAN_TUGAS_AKHIR_2023.md) — sourced university-wide final-thesis rules, with proposal-scope limitations.
- [Anonymized student proposal example analysis](docs/PROPOSAL_SAMPLE_ANALYSIS_FISIKA_UNHAS.md) — observed student practice and methodology-review test cases; not an approved template.

The public repository stores only anonymized analysis, not the student-supplied PDF or personal identifiers. Official rules always take precedence over sample student work.

## What exists today

The current repository is a local-first Streamlit literature-research MVP. Its implemented capabilities are:

| Capability | Current implementation |
|---|---|
| Research brief import | PDF, DOCX, TXT |
| Topic profiling | Local heuristic extraction; optional LLM-assisted extraction |
| Scholarly discovery | OpenAlex, Crossref, Semantic Scholar |
| Record consolidation | DOI normalization and exact normalized-title fallback |
| Relevance ranking | Explainable metadata/abstract-based heuristic |
| Paper library | SQLite persistence and search history |
| Full-text import | User-supplied PDF with an extractable text layer |
| AI paper analysis | Optional OpenAI-compatible Chat Completions endpoint |
| Evidence verification | Model-proposed quotations matched against extracted PDF page text |
| Exports | XLSX, CSV, BibTeX |

The existing literature-discovery and paper-analysis modules are intended to become tools used by the future research workflow. They are not, by themselves, an autonomous supervisor.

## Target student journey

1. **Discovery:** converse with a student who may have no research idea yet; learn interests, context, skills, access, and constraints.
2. **Topic exploration:** propose several research directions and explain the problem each direction could address.
3. **Topic validation:** compare relevance, feasibility, available evidence, data access, and supportable novelty claims.
4. **Problem formulation:** build the background argument, research gap, scope, research questions, objectives, and expected contribution.
5. **Research design:** align the research approach, data, population or dataset, instruments, procedure, analysis, validation, and ethics.
6. **Proposal builder:** draft the required proposal sections using the selected program's guide and verified sources.
7. **AI supervisor review:** critique the proposal using general academic criteria plus the selected program's rubric.
8. **Revision and readiness:** track findings, student decisions, and revisions; produce a new draft and a transparent readiness report.

A student must confirm consequential decisions, especially the selected topic, research questions, and methodology. AVYRA should explain recommendations rather than silently decide for the student.

## Target review model

The review uses three explicit layers:

- **General academic baseline:** logical coherence, evidence quality, problem–objective–method alignment, feasibility, ethics, clarity, and citation integrity.
- **Program-specific profile:** the department's official proposal guide, assessment rubric, required structure, discipline-specific expectations, and citation style.
- **Student-provided supervisor preferences:** optional feedback, examples, or preferences shared by the student. These are contextual guidance, not proof of an individual lecturer's identity or a substitute for official policy.

Official institutional documents take precedence over generic defaults. Conflicts and missing requirements must be surfaced to the student.

## Architecture and implementation documents

- [Product vision and MVP scope](docs/PRODUCT_VISION.md)
- [System and target technical architecture](docs/RESEARCH_SUPERVISOR_ARCHITECTURE.md)
- [Agent workflow and quality gates](docs/AGENT_WORKFLOW.md)
- [Proposed database model](docs/DATA_MODEL.md)
- [Implementation roadmap and acceptance criteria](docs/ROADMAP.md)
- [Current architecture and migration approach](docs/ARCHITECTURE.md)
- [Pilot profile: Fisika Elektronika dan Instrumentasi](docs/PILOT_PROFILE_FISIKA_ELEKTRONIKA_INSTRUMENTASI.md)
- [Summary of Unhas Thesis Guide 2023](docs/UNHAS_PEDOMAN_TUGAS_AKHIR_2023.md)
- [Machine-readable pilot profile](profiles/fisika-elektronika-instrumentasi.v1.json)

## Technology direction

The MVP should remain a **modular monolith**:

- Python 3.11+ and the existing Streamlit application for the student workspace.
- SQLite with additive, versioned migrations for local-first project persistence.
- A deterministic workflow orchestrator that invokes bounded specialist-agent steps.
- The existing OpenAI-compatible LLM adapter, extended with validated structured outputs and prompt versioning.
- Existing scholarly providers and paper-analysis tools, reused through explicit service interfaces.
- Existing document tooling, extended to generate editable DOCX proposal drafts.

This avoids introducing distributed services, a vector database, or a complex agent framework before the core student journey has been validated.

## Quick start: current literature MVP

### Requirements

- Python 3.11 or later.
- Internet access for scholarly metadata APIs.
- An LLM API key is optional. Discovery and relevance ranking work without it.

### Linux

~~~bash
git clone https://github.com/allkinn/avyra.git
cd avyra
chmod +x start.sh
./start.sh
~~~

### Windows PowerShell

~~~powershell
git clone https://github.com/allkinn/avyra.git
cd avyra
.\start.ps1
~~~

Open the local Streamlit URL, usually http://localhost:8501.

## Configuration

Copy .env.example to .env and edit it locally:

~~~dotenv
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=

CONTACT_EMAIL=
OPENALEX_API_KEY=
SEMANTIC_SCHOLAR_API_KEY=
~~~

The LLM endpoint must support Chat Completions. Provider pricing and data-retention terms should be reviewed before enabling cloud analysis. A ChatGPT subscription and API usage are separate products.

## Privacy and academic integrity

- Local source files, databases, PDFs, and exports must remain outside Git.
- Cloud LLM processing must be explicit and disclosed at the point of use.
- Student-provided supervisor feedback is optional and should be treated as private project context.
- Every generated scholarly claim must be traceable to a source or marked as an unsupported placeholder.
- AVYRA must not fabricate references, DOI values, page quotations, methods, datasets, or research results.
- Students remain responsible for understanding, verifying, and defending their work.
- AVYRA supports preparation for supervisor discussion; it does not impersonate a real lecturer or guarantee proposal approval.

Read [docs/SECURITY.md](docs/SECURITY.md) before enabling cloud LLM analysis or publishing a fork.

## Development checks

~~~bash
pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q app.py litreview tests
pytest -q
ruff check .
~~~

CI runs compilation, tests, and lint on Python 3.11 for pushes and pull requests to main.

## Roadmap

The detailed staged roadmap and definition of done are in [docs/ROADMAP.md](docs/ROADMAP.md). The pilot campus context is now mapped to Sarjana Fisika, FMIPA, Universitas Hasanuddin. Next, obtain the current prodi/faculty proposal guide and template, proposal-stage rubric, citation instruction, and laboratory safety procedures.
