# Proposed Data Model

## 1. Design goals

The database must support a persistent student research journey while preserving the current literature library and search history.

- Keep SQLite for the local-first MVP.
- Preserve existing search_runs, papers, run_papers, paper_files, and paper_analyses tables.
- Additive, versioned migrations only; never reset an existing user's database.
- Store project decisions, stage runs, proposal versions, review findings, and source provenance.
- Snapshot the active academic-profile version when a project begins or changes profile.
- Keep uploaded documents and generated exports in local data storage, not in Git.
- Do not persist API secrets or unnecessary personal information.

## 2. Entity relationship overview

~~~mermaid
erDiagram
    ACADEMIC_PROFILES ||--o{ ACADEMIC_PROFILE_VERSIONS : versions
    ACADEMIC_PROFILE_VERSIONS ||--o{ PROFILE_DOCUMENTS : contains
    ACADEMIC_PROFILE_VERSIONS ||--o{ RESEARCH_PROJECTS : configures
    RESEARCH_PROJECTS ||--o{ STAGE_RUNS : executes
    RESEARCH_PROJECTS ||--o{ TOPIC_CANDIDATES : explores
    RESEARCH_PROJECTS ||--o{ RESEARCH_DECISIONS : confirms
    RESEARCH_PROJECTS ||--o{ PROJECT_PAPERS : cites
    PAPERS ||--o{ PROJECT_PAPERS : linked_as
    RESEARCH_PROJECTS ||--o{ PROPOSAL_VERSIONS : produces
    PROPOSAL_VERSIONS ||--o{ PROPOSAL_SECTIONS : contains
    PROPOSAL_VERSIONS ||--o{ REVIEW_REPORTS : reviewed_by
    REVIEW_REPORTS ||--o{ REVIEW_FINDINGS : records
    REVIEW_FINDINGS ||--o{ REVISION_TASKS : creates
    PROPOSAL_SECTIONS ||--o{ SECTION_CITATIONS : cites
    PAPERS ||--o{ SECTION_CITATIONS : supports
~~~

Existing PAPERS refers to the repository's current papers table. The diagram shows the target logical model; exact foreign-key names should follow the migration implementation.

## 3. Existing tables to preserve

| Table | Existing purpose | Target use |
|---|---|---|
| search_runs | Search profile, queries, providers, result count | Continue to store literature retrieval runs |
| papers | Normalized scholarly records | Shared source registry for project citations |
| run_papers | Search-run-to-paper relation and per-run scores | Preserve search provenance |
| paper_files | Local imported paper PDF paths | Preserve paper-file provenance |
| paper_analyses | Full-text analysis and evidence score | Reuse verified analysis as supporting research evidence |

Do not repurpose the existing tables as project tables. Add explicit linking tables instead.

## 4. New core tables

### academic_profiles

Represents the institution/faculty/program identity.

Suggested columns:

- id — primary key.
- institution_name, faculty_name, program_name, program_code.
- degree_level.
- is_active.
- created_at, updated_at.

Only one pilot profile needs to be active for the MVP, but the schema should allow more profiles later.

### academic_profile_versions

Immutable configuration snapshot.

Suggested columns:

- id — primary key.
- academic_profile_id — foreign key.
- version_label and effective_date.
- proposal_structure_json.
- general_rubric_json and program_rubric_json.
- citation_style and formatting_rules_json.
- methodology_guidance_json.
- status, created_at, created_by_label.

When official requirements change, create a new version instead of silently changing the rules used by an existing project.

### profile_documents

Stores metadata and extracted text for official and optional guidance documents.

Suggested columns:

- id — primary key.
- profile_version_id — foreign key.
- document_type: guide, rubric, template, approved_example, or supervisor_context.
- title, source_url, source_label, document_version, effective_date.
- storage_path, content_hash, extracted_text, page_map_json.
- authority_level, is_active, created_at.

Store file paths relative to the AVYRA data directory. Keep actual files out of Git. Supervisor context must be clearly labeled as student-provided, optional, and private.

### research_projects

One student research journey.

Suggested columns:

- id — primary key.
- project_name.
- profile_version_id — foreign key.
- current_stage and status.
- student_context_json — interests, skills, constraints, resources, and current academic state.
- selected_topic_id — nullable until a topic is confirmed.
- created_at, updated_at, archived_at.

For the local MVP, do not add a complex user/tenant model prematurely. Add user ownership and authentication when multi-user deployment is planned.

### stage_runs

Durable record of every orchestrated step or agent call.

Suggested columns:

- id — primary key.
- project_id — foreign key.
- stage_key, agent_key, status.
- input_summary_json and output_json.
- prompt_version, schema_version, model_id.
- source_ids_json and warnings_json.
- usage_json, duration_ms, error_code, redacted_error.
- started_at, completed_at.

Do not store secrets or raw provider request headers. Avoid duplicating whole uploaded documents in run logs.

### topic_candidates

Research directions explored for a project.

Suggested columns:

- id — primary key.
- project_id — foreign key.
- title, problem_summary, scope_json.
- candidate_status.
- feasibility_json, literature_coverage_json.
- gap_statement, novelty_claim, novelty_limitations.
- created_from_stage_run_id — foreign key.
- created_at, updated_at.

A novelty claim must include a qualification and evidence references; it is not a boolean fact.

### research_decisions

Student-confirmed decisions that downstream stages depend on.

Suggested columns:

- id — primary key.
- project_id — foreign key.
- decision_key, decision_value_json, rationale.
- status: proposed, confirmed, superseded, or withdrawn.
- confirmed_by_label, source_stage_run_id.
- created_at, confirmed_at, superseded_at.

Keep the history. Do not overwrite a confirmed methodology or scope without recording the replacement and marking dependent sections stale.

### project_papers

Links a project to the existing papers library.

Suggested columns:

- id — primary key.
- project_id — foreign key.
- paper_id — foreign key to papers.
- usage_role: background, theory, method, comparison, or other.
- relevance_note, verified_status, added_at.
- UNIQUE(project_id, paper_id).

### proposal_versions

One immutable saved version of the structured proposal.

Suggested columns:

- id — primary key.
- project_id — foreign key.
- version_number, status, source_stage_run_id.
- profile_version_id — foreign key.
- document_path — optional rendered DOCX path.
- change_summary, created_at, created_by_label.

A rendered DOCX is an export of the structured proposal, not the only stored copy.

### proposal_sections

Structured section content for a proposal version.

Suggested columns:

- id — primary key.
- proposal_version_id — foreign key.
- section_key, heading, content_markdown.
- status: draft, needs_input, reviewed, or stale.
- source_ids_json, assumptions_json, text_hash.
- updated_at.
- UNIQUE(proposal_version_id, section_key).

### section_citations

Explicit links from proposal sections to stored scholarly sources.

Suggested columns:

- id — primary key.
- proposal_section_id — foreign key.
- paper_id — foreign key to papers.
- citation_key, citation_context, claim_summary.
- verification_status, page_reference, quotation_text.
- created_at.

If citation style requires bibliography-only or non-paper sources, extend the source registry with a generic research_sources table rather than forcing every source into papers.

### review_reports

One academic review of one proposal version.

Suggested columns:

- id — primary key.
- proposal_version_id — foreign key.
- profile_version_id — foreign key.
- reviewer_agent_version, overall_summary.
- readiness_status, aggregate_score — nullable.
- general_rubric_result_json, program_rubric_result_json.
- created_at.

### review_findings

Criterion-level issues identified in a review.

Suggested columns:

- id — primary key.
- review_report_id — foreign key.
- proposal_section_id — nullable foreign key.
- finding_key, rubric_criterion_id, severity, blocks_readiness.
- issue, rationale, evidence_json, recommended_action.
- status, created_at, resolved_at.

### revision_tasks

Tracks how a student responds to a finding.

Suggested columns:

- id — primary key.
- review_finding_id — foreign key.
- assigned_action, student_response, resolution_note.
- status: open, in_progress, addressed, reopened, or deferred.
- resulting_proposal_version_id — nullable foreign key.
- created_at, updated_at.

## 5. Optional support tables

Add only when the use case is implemented:

- **research_sources:** generic source registry for websites, books, institutional reports, datasets, laws, and documents not represented by the papers table.
- **audit_events:** non-sensitive records of student approvals, consent changes, exports, and important project state transitions.
- **document_chunks:** chunk text and page/section provenance for local profile-document retrieval.
- **workflow_events:** append-only workflow transition history if stage_runs and research_decisions are not sufficient.
- **user_accounts:** ownership and authentication for a future multi-user deployment.

## 6. Data lifecycle and integrity rules

- Use foreign keys and indexes for project_id, stage, status, profile version, proposal version, and paper DOI.
- Use transactions for saving a stage result and advancing project state.
- Create new proposal versions instead of overwriting reviewed drafts.
- Mark dependent outputs stale when a confirmed upstream decision changes.
- Keep profile versions immutable after use by a project.
- Make migration scripts idempotent and test them against a copy of an existing MVP database.
- Use parameterized SQL only.
- Avoid storing unnecessary student personal data.
- Exclude databases, profile documents, PDFs, DOCX drafts, and exports from Git.

## 7. Migration sequence

1. Add schema version tracking and an additive migration runner.
2. Create academic profile and profile-version tables.
3. Create research project, stage-run, candidate, and decision tables.
4. Create project-to-paper links to reuse the existing literature library.
5. Add proposal version/section and citation-link tables.
6. Add review report, finding, and revision-task tables.
7. Add indexes, foreign-key tests, migration rollback strategy, and backup instructions.

Do not execute the complete schema in one destructive rewrite. Implement and test each migration as a separate change.
