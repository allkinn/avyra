# Architecture

## 1. Current implementation

AVYRA is currently a local-first Streamlit application backed by SQLite. The UI entry point is app.py; literature-research logic lives in the litreview package.

| Module | Current responsibility |
|---|---|
| analyzer.py | Heuristic and optional LLM-assisted research profile extraction |
| config.py | Product constants, default research clusters, scoring weights, date window |
| db.py | SQLite schema, compatibility migrations, search-run and paper persistence |
| document.py | PDF/DOCX/TXT extraction and page-aware PDF text preparation |
| exporters.py | DataFrame, XLSX, CSV, and BibTeX serialization |
| llm.py | Optional OpenAI-compatible JSON Chat Completions client |
| paper_analysis.py | Full-text analysis prompt and evidence verification orchestration |
| scoring.py | Relevance components, quote verification, evidence score aggregation |
| sources.py | OpenAlex, Crossref, Semantic Scholar requests and deduplication |

Current data flow:

1. A research brief is converted into text locally.
2. A research profile is produced heuristically or with an explicitly enabled LLM.
3. The user reviews the profile, clusters, and search queries.
4. Queries are sent to enabled scholarly metadata providers.
5. Provider records are normalized and deduplicated.
6. Per-paper relevance calculations are stored alongside each search run.
7. Optional article PDFs are stored under data/pdfs/ and referenced in SQLite.
8. An explicitly requested LLM analysis receives extracted PDF text and page labels.
9. Returned quotations are matched against the corresponding extracted page before evidence-score aggregation.
10. Users export library data for further manual review.

## 2. Target architecture: AI Research Supervisor

The product target adds a guided, persistent research workflow without replacing the current literature engine.

~~~mermaid
flowchart TD
    UI[Student Workspace / Streamlit] --> APP[Application Services]
    APP --> WF[Research Workflow Orchestrator]
    WF --> GATE[Stage and Human Approval Gates]
    GATE --> AGENTS[Bounded Specialist Agents]
    AGENTS --> TOOLS[Research Tools and Document Services]
    TOOLS --> SOURCES[OpenAlex / Crossref / Semantic Scholar]
    TOOLS --> KB[Program Knowledge Base]
    TOOLS --> LLM[LLM Provider Adapter]
    AGENTS --> VALID[Schema, Citation, and Alignment Validators]
    VALID --> WF
    WF --> DB[(SQLite Project Store)]
    DB --> UI
    VALID --> DOCX[Proposal DOCX Export]
~~~

### Architectural choice

Use a **modular monolith with agent-like application services** for the first release. Do not introduce independently deployed microservices or an unconstrained autonomous-agent framework for the MVP.

The orchestrator owns the workflow state. Specialist agents receive a bounded input, a documented instruction set, a limited set of tools, and a typed output contract. They cannot skip approval gates or silently modify a student's confirmed decisions.

### Proposed application layers

| Layer | Responsibility | Target location |
|---|---|---|
| Presentation | Onboarding, conversation, stage views, editor, review report | app.py initially; later ui/ |
| Application | Use cases, workflow transitions, approvals, revision commands | avyra/application/ |
| Domain | Projects, stage states, topic candidates, decisions, findings, invariants | avyra/domain/ |
| Agents | Specialist prompts, inputs, structured outputs, orchestration adapters | avyra/agents/ |
| Services | Literature search, document parsing, citation checks, DOCX export | Existing litreview modules plus avyra/services/ |
| Infrastructure | SQLite repositories, LLM provider, external APIs, file storage | litreview/ initially; later avyra/infrastructure/ |

Keep the existing litreview package importable during migration. Move functionality behind service interfaces first; rename or relocate modules only when regression tests cover the behavior.

## 3. Orchestration and agent execution

The workflow is a persisted state machine. A stage can be pending, in_progress, waiting_for_student, completed, blocked, or failed.

The orchestrator should:

1. Load the project, current stage, academic-profile version, and confirmed decisions.
2. Check required inputs and stage preconditions.
3. Create a stage-run record with prompt and model version metadata.
4. Invoke the relevant specialist with only the context required for that stage.
5. Validate the returned structured output.
6. Validate source identifiers, citations, and cross-section consistency where applicable.
7. Persist the result and provenance.
8. Either request student input, advance to the next permitted stage, or mark the workflow blocked with a clear explanation.

A failed or invalid agent response must not advance the project. Retry only bounded transient failures; do not retry semantic failures indefinitely.

## 4. Agent boundaries

| Agent | Responsibility | Must not do |
|---|---|---|
| Discovery Agent | Elicit interests, resources, skills, and constraints | Invent the student's experience or decide a topic |
| Research Agent | Search and summarize relevant scholarly evidence | Invent publications, metadata, or quotations |
| Topic Validator | Assess fit, scope, feasibility, and supportable gap claims | Call a gap novel merely because few search results appeared |
| Methodology Agent | Propose and justify a coherent research design | Select a method without explaining its fit to the question and data |
| Proposal Writer | Draft approved sections from accepted project decisions and source evidence | Add unsupported facts or silently change confirmed methods |
| Academic Reviewer | Evaluate against general and program-specific criteria | Claim to be the student's actual supervisor or guarantee approval |
| Citation Auditor | Check metadata, in-text citations, reference matching, and provenance | Treat an unverified citation as valid |
| Revision Agent | Turn findings into actionable revisions and track resolution | Mark a finding resolved without checking the revised section |

## 5. Academic profile and knowledge base

An academic profile represents one institution/faculty/program combination and is versioned. It contains:

- Required proposal structure and section instructions.
- General and program-specific review criteria with weights and severity rules.
- Methodological expectations and discipline vocabulary.
- Citation style and formatting rules.
- Official guide, rubric, template, and other source documents.
- Provenance, effective date, and version for each governing document.

The MVP activates one selected program profile. It must remain data-driven so a second profile can be added without changing agent code.

The hybrid review has three layers:

1. A stable general-academic baseline.
2. The active program's official guide and rubric.
3. Optional, student-provided supervisor preferences or feedback.

An official current institutional rule outranks a generic default. A supervisor preference cannot override an official requirement unless the student explicitly records that the institution permits the exception. Conflicts must be shown, not silently reconciled.

For the first release, retrieve guide and rubric passages using metadata filters and SQLite FTS5 or another local lexical index. Add embeddings/vector retrieval only after retrieval quality is measured.

## 6. Structured outputs and validation

Each agent output must be machine-readable and validated before persistence. Prefer Pydantic models or equivalent strict schemas for:

- Topic candidate and feasibility assessment.
- Research question and objective set.
- Methodology design.
- Section draft with source references.
- Review finding and revision action.
- Stage result and student approval request.

Reject unexpected fields where practical. Required fields must be explicit. Store schema version, prompt version, model identifier, and source identifiers with each run.

Important validation rules:

- A source citation must point to a stored source record.
- A page quotation must retain its page and file provenance.
- A novelty statement must link to comparative literature evidence and a qualified claim.
- The research question, objective, data, method, and evaluation plan must pass an alignment check.
- Missing evidence must be represented as a gap or TODO, not generated as fact.

## 7. Privacy, reliability, and cost controls

- Keep the local-first model for the MVP.
- Ask for explicit consent before sending project text, uploaded guides, or supervisor feedback to a cloud LLM.
- Show what content will be sent and to which configured provider.
- Do not log API keys, raw authenticated URLs, or full private document contents.
- Store prompt/model identifiers and usage metadata, not secrets.
- Use bounded context windows, source excerpts, caching, and stage-level run records to control cost.
- Make all stage transitions idempotent where possible.
- Keep agent calls replaceable behind interfaces so the provider can change without rewriting workflow logic.

## 8. Migration approach

1. Preserve current Streamlit UI, literature modules, and database tables.
2. Add the project domain and additive SQLite migrations.
3. Wrap current scholarly search and paper analysis as reusable services.
4. Add the workflow orchestrator and one stage at a time.
5. Add the program knowledge base and review rubric configuration.
6. Add proposal generation and document export.
7. Replace parts of the current navigation only after the new workflow is usable end to end.

Do not delete search history, papers, imported PDFs, or existing analysis data during migration.
