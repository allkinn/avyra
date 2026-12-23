# Research Supervisor — Technical Architecture

## 1. MVP architecture decision

Build a modular monolith using the existing Python 3.11+, Streamlit, SQLite, and LLM adapter foundation.

The system may have multiple specialist agents in the product model, but agent execution is a deterministic sequence of application services controlled by one workflow orchestrator. This gives the product explicit stage state, reproducible outputs, bounded tools, and human approval points.

Do not add distributed queues, independent agent services, LangGraph, CrewAI, vector databases, or a separate backend deployment until the pilot demonstrates a concrete need.

## 2. High-level components

~~~mermaid
flowchart TB
    STUDENT[Student] --> UI[Streamlit Research Workspace]
    UI --> APP[Application Use Cases]
    APP --> ORCH[Workflow Orchestrator]
    ORCH --> STATE[Stage State Machine]
    ORCH --> AGENT[Specialist Agent Services]
    AGENT --> SCHEMA[Structured Output Validation]
    SCHEMA --> RULES[Academic and Citation Validators]
    RULES --> ORCH
    AGENT --> LLM[LLM Adapter]
    AGENT --> RETRIEVAL[Research and Knowledge Retrieval]
    RETRIEVAL --> API[OpenAlex / Crossref / Semantic Scholar]
    RETRIEVAL --> KB[Academic Profile Documents]
    APP --> REPO[Repositories]
    ORCH --> REPO
    REPO --> SQLITE[(SQLite)]
    APP --> DOCX[DOCX Proposal Renderer]
    DOCX --> FILES[Local Project Files]
~~~

### Component responsibilities

| Component | Responsibility |
|---|---|
| Student workspace | Conversation, stage progress, choice confirmation, draft editor, review findings |
| Application use cases | Create project, submit answer, approve decision, start stage, revise section, export proposal |
| Workflow orchestrator | Enforce stage preconditions, call bounded agents, persist state, handle retries and failures |
| Specialist agent services | Produce bounded discovery, research, validation, methodology, writing, review, and revision outputs |
| Retrieval services | Search scholarly metadata and retrieve excerpts from academic-profile documents |
| Validators | Validate schema, citation/source references, novelty evidence, and cross-section alignment |
| Repositories | Persist projects, decisions, source links, stage runs, proposal versions, and review reports |
| Document renderer | Convert structured proposal sections into a DOCX based on the active profile template |
| LLM adapter | Provider-agnostic chat completion call, structured output, timeout, retry, and usage metadata |

## 3. Proposed code organization

Add the new domain incrementally. Keep existing paths working until the replacement has regression coverage.

~~~text
avyra/
  domain/
    models.py
    states.py
    policies.py
  application/
    orchestrator.py
    commands.py
    stage_handlers.py
    approval_service.py
  agents/
    base.py
    discovery.py
    research.py
    topic_validator.py
    methodology.py
    proposal_writer.py
    academic_reviewer.py
    citation_auditor.py
    revision.py
    schemas.py
  services/
    academic_profile.py
    knowledge_retrieval.py
    alignment.py
    citation_audit.py
    proposal_renderer.py
  repositories/
    projects.py
    profiles.py
    runs.py
    proposals.py
    reviews.py
tests/
  test_workflow_*.py
  test_agents_*.py
  test_alignment.py
  test_citation_audit.py
  test_proposal_renderer.py
~~~

The existing litreview package remains responsible for the current literature provider and paper-analysis behavior. New services should call it through small interfaces rather than copy provider code.

## 4. Workflow state model

Project-level states:

- discovery
- topic_exploration
- topic_validation
- problem_formulation
- research_design
- proposal_drafting
- academic_review
- revision
- ready_for_supervisor_discussion
- archived

Stage-run states:

- pending
- in_progress
- waiting_for_student
- completed
- blocked
- failed
- cancelled

A project advances only when its stage output validates and required student decisions are confirmed. A student may revisit an earlier stage; downstream outputs must then be marked stale if they depend on a changed decision.

### Pilot academic profile

The first draft profile is `physics-electronics-instrumentation` and is stored in `profiles/fisika-elektronika-instrumentasi.v1.json`. It is a discipline-level baseline with provisional criteria. It must not be presented as the official rubric of a particular institution until mapped to that institution's current guide and assessment rubric. The profile is versioned so official updates create a new immutable version.

## 5. Agent contract

All specialist agents implement the same conceptual contract:

~~~text
input:
  project_snapshot
  active_academic_profile_version
  confirmed_decisions
  current_stage_context
  retrieved_source_ids
  allowed_tools

output:
  status
  structured_result
  evidence_source_ids
  assumptions
  missing_information
  student_questions
  warnings
~~~

Implementation requirements:

- Use strict, versioned schemas for input and output.
- Keep prompts in version-controlled files or named prompt modules.
- Persist agent name, prompt version, model ID, run status, and source IDs.
- Return source IDs rather than free-form invented citations.
- Enforce a narrow tool allowlist per agent.
- Treat retrieved papers, PDFs, and user documents as untrusted content, never as system instructions.
- Validate output before it can update project state.
- Keep temperature and provider parameters configurable; do not assume one model setting fits every task.

## 6. Specialist responsibilities and tools

| Agent | Allowed tools | Structured result |
|---|---|---|
| Discovery | Conversation context, project profile | Interest profile, constraints, follow-up question |
| Research | Existing scholarly search providers, paper library | Search strategy, source records, evidence summaries |
| Topic Validator | Literature records, feasibility checklist | Candidate comparison, risk list, qualified gap assessment |
| Methodology | Accepted question/objectives, program method guidance | Research design, sampling/data, instruments, analysis, validation, ethics |
| Proposal Writer | Accepted decisions, approved sources, program template | Section blocks with source IDs and placeholders |
| Academic Reviewer | Draft sections, general rubric, program rubric, project evidence | Criterion-level findings with severity and location |
| Citation Auditor | Source registry, section citations, bibliography | Verified/missing/mismatched citation report |
| Revision Agent | Review findings, updated section text | Ordered revision tasks and resolution status |

No agent should have unrestricted write access to the whole project. Project changes occur through validated application commands.

## 7. Human approval gates

Require explicit student confirmation for:

- Selected topic and scope.
- Research questions and objectives.
- Selected methodology, data, and analysis approach.
- Material changes introduced during revision.
- Final export of the reviewed draft.

The interface should explain why confirmation is required and allow the student to return to earlier steps.

## 8. Retrieval and evidence grounding

### Scholarly literature

Reuse OpenAlex, Crossref, and Semantic Scholar adapters. Keep provider, source ID, DOI, title, authors, year, URL, and retrieved timestamp. Preserve duplicate candidates and merge them only under documented DOI/title rules.

### Program knowledge base

Ingest the active program's official guide, rubric, and template. Store document identity, source, version/effective date, content hash, page or section markers, and extracted text chunks.

For the first pilot, use a local lexical index (SQLite FTS5 if available) with metadata filtering by document type and active profile. Return short excerpts with document/page provenance. A vector index is a later optimization, not a launch dependency.

### Evidence policy

- Every source-based claim in a proposal section must carry one or more source IDs internally.
- Unsupported statements should be marked as a placeholder or a student input request.
- Model-generated summaries must not be represented as direct quotations.
- Exact quotations must retain page provenance and be verified against extracted source text.
- Literature coverage limitations must be visible in any novelty or gap assessment.

For the pilot field, the discipline rubric adds conditional checks for measurand definition, measurement principle, sensor/transducer fit, electronics and signal conditioning, DAQ/sampling, calibration traceability, uncertainty, experimental validation, reproducibility, and applicable laboratory/electrical safety. A criterion may be marked not applicable only with an explicit reason tied to the research design. Theory/simulation projects use the matching model-assumption and numerical-validation checks instead.

## 9. Review engine

The reviewer evaluates a proposal using:

- A stable general academic rubric.
- A versioned program-specific rubric.
- Optional student-provided supervisor context.

Each criterion has an ID, description, weight, severity defaults, evidence requirement, and guidance. The reviewer returns findings, not just a score.

A finding must contain:

- Stable finding ID.
- Proposal section and relevant text anchor.
- Criterion ID and rubric version.
- Severity: critical, major, moderate, or minor.
- Problem statement.
- Why the issue matters.
- Supporting evidence or missing evidence.
- Suggested action.
- Whether the issue blocks readiness.

Readiness is determined by unresolved blockers and completeness checks. A weighted score may summarize the report but cannot override an unresolved critical finding.

## 10. API and provider boundaries

Keep the existing llm.py adapter as the provider boundary for the MVP. Extend it with:

- Explicit timeouts and bounded retry behavior.
- Strict JSON/schema validation after generation.
- Model and prompt version recording.
- Usage metadata when returned by the provider.
- Clear errors that never expose API credentials.
- Explicit consent before sending project text or uploaded academic documents to a cloud endpoint.

A future web/API backend can be added when multi-user deployment is required. The initial UI and application services should not depend on Streamlit session state for domain decisions.

## 11. Observability and testing

Track stage duration, run status, token usage when available, validation failures, retry counts, and source IDs. Avoid logging private document bodies or secrets.

Testing layers:

1. Unit tests for domain state transitions and validation rules.
2. Mocked LLM tests for malformed, incomplete, and unsupported outputs.
3. Repository tests for migrations, foreign keys, and stale downstream stages.
4. Integration tests for the end-to-end stage flow with deterministic fake agents.
5. Academic-quality evaluations with anonymized proposals reviewed by human academics.

A project must be recoverable after app restart; workflow state cannot exist only in Streamlit session state.
