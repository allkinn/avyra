# AVYRA Implementation Roadmap

## 1. Delivery strategy

Ship one complete student journey for the discipline pilot **Fisika Elektronika dan Instrumentasi** in the campus context of **Program Studi Sarjana Fisika, FMIPA, Universitas Hasanuddin**. The institution and formal program identity are mapped from official pages. The uploaded university-wide SK Rektor 10438/2023 final-thesis guide has been mapped; proposal-specific rules still require the current prodi/faculty proposal guide, template, and rubric.

The target is a working vertical slice: a student who begins without a research title can reach an editable proposal draft following the confirmed Sarjana Fisika proposal template, with traceable references, an academic review report, and a revision checklist. Do not assume Chapters I–III until the local template is obtained.

Build in small increments on the current Streamlit + SQLite application. Preserve the literature search MVP and reuse it as a research service.

## 2. Phase 0 — Fisika Elektronika dan Instrumentasi (Sarjana Fisika, Unhas)

### Work

- Set the pilot field to Fisika Elektronika dan Instrumentasi.
- Map the confirmed institution and formal program: Universitas Hasanuddin, FMIPA, Program Studi Sarjana Fisika; keep the pilot discipline label separate from the program name.
- Use the uploaded university-wide 2023 final-project guide and the separate 2025 assessment rubric as sourced institutional context, while recording their scope limits.
- Record the 2023 guide's final-skripsi structure, no-separate-literature-review rule, writing/ethics rules, final-manuscript formatting, and reference guidance.
- Flag the illustrative contents-page numbering gap (BAB II to BAB IV) in Lampiran 8a; do not infer a missing chapter rule from this example.
- Collect the current Sarjana Fisika proposal guide, approved template, proposal-stage rubric, citation instruction, and laboratory/electrical safety procedures.
- Identify which documents are official and record version/effective dates.
- Confirm the exact proposal chapter structure only from the current approved proposal guide/template.
- Analyze the user-provided 31-page Fisika proposal as an anonymized student-practice example; keep it separate from official rules and do not commit the raw PDF or student identifiers.
- Turn its methodological strengths and weaknesses into reviewer regression cases (design/repetition, calibration, sampling, synchronization, statistics, IoT, ethics, and citation audit).
- Collect additional examples only with permission and anonymize them before adding derived analysis to the public repository.
- Define the general academic baseline and program-specific criteria.

### Deliverables

- One versioned draft discipline profile for Fisika Elektronika dan Instrumentasi under Sarjana Fisika, FMIPA, Unhas.
- A sourced Unhas academic-context registry with document identifiers, dates, URLs, and scope warnings.
- Required proposal section map and proposal formatting rules after the current program/faculty template is supplied.
- General academic rubric plus a draft discipline rubric, clearly distinguished from official assessment rules.
- An anonymized student-proposal practice analysis and a set of methodology/citation reviewer test cases, explicitly marked as non-authoritative.
- Source documents and their provenance.

### Acceptance criteria

- The pilot field is explicitly named Fisika Elektronika dan Instrumentasi.
- The institution and formal program identity are recorded separately from the pilot discipline label.
- University-wide final-project guidance and assessment criteria are sourced and their scope limits are documented.
- Missing department/faculty proposal rules are explicit; AVYRA does not invent them.
- Draft discipline criteria are mapped to the official rubric or explicitly retained as provisional.
- Each required section maps to a guide or institutional rule.
- Ambiguities and conflicts are documented instead of guessed.

## 3. Phase 1 — Student workspace and persistent project foundation

### Work

- Add a student entry flow for: no idea, area of interest, existing title, or existing draft.
- Add a persistent research project model.
- Add academic profile and document metadata.
- Implement additive SQLite migrations and schema versioning.
- Add project overview, current stage, decisions, and next action.
- Keep literature search and the existing library accessible.

### Deliverables

- Project creation and resume flow.
- Academic profile loader.
- Database migration and repository layer.
- Initial student workspace navigation.

### Acceptance criteria

- A project survives app restart.
- A project is attached to a specific profile version.
- A student can leave and resume without losing stage or confirmed decisions.
- Existing papers, search history, PDF paths, and paper analyses remain readable.

## 4. Phase 2 — Discovery, research exploration, and topic validation

### Work

- Implement the Discovery Agent as a guided conversational service.
- Capture interests, capabilities, resources, access, constraints, and unknowns.
- Wrap current scholarly providers behind a research service interface.
- Generate a shortlist of research directions with evidence and feasibility assumptions.
- Implement topic comparison and a student confirmation gate.
- Store source IDs, topic candidates, and decision history.

### Deliverables

- Discovery conversation.
- Topic exploration view.
- Literature evidence shortlist.
- Topic validation report and selected-topic decision.

### Acceptance criteria

- A no-title test student can reach a shortlist without entering a title.
- Every scholarly item in the shortlist has source provenance.
- Feasibility assumptions and missing information are visible.
- A topic cannot become selected without student confirmation.
- Novelty wording is qualified by actual search coverage.

## 5. Phase 3 — Problem formulation and methodology design

### Work

- Build structured background, problem, gap, scope, question, and objective artifacts.
- Implement deterministic question-to-objective mapping checks.
- Implement the Methodology Agent using accepted decisions and program guidance.
- Produce a question/objective/data/method/analysis alignment matrix.
- Include ethics, privacy, permissions, and safety checks where relevant.
- Add revision loops when a design cannot answer the research question.

### Deliverables

- Problem formulation workspace.
- Research question and objective set.
- Methodology design and justification.
- Alignment matrix.

### Acceptance criteria

- Every confirmed research question maps to an objective.
- Each objective has a method and data source capable of addressing it.
- Missing sampling, instrument, or analysis details are shown as questions or blockers.
- Changing a confirmed question marks dependent methodology content stale.

## 6. Phase 4 — Proposal Builder and document export

### Work

- Store proposal content as structured, versioned sections.
- Build a program-driven section template.
- Implement section-level drafting with source IDs and visible placeholders.
- Add in-text citation and bibliography rendering.
- Generate an editable DOCX using the approved program template.
- Add a pre-export structure and citation check.

### Deliverables

- Editable Chapters I–III draft (or configured equivalent).
- DOCX export.
- Source list and citation audit.
- Missing-information checklist.

### Acceptance criteria

- Required program sections and order are respected.
- Every generated citation maps to an existing source or is explicitly marked unverified.
- Unsupported student-specific claims remain visible as placeholders.
- Regenerating DOCX does not change the saved structured proposal.
- A document can be reopened and edited without losing source provenance.

## 7. Phase 5 — Hybrid Academic Reviewer

### Work

- Implement the general academic rubric.
- Load program-specific rubric and guide passages.
- Add optional student-provided supervisor context with explicit privacy handling.
- Produce section-anchored findings with criterion, severity, rationale, evidence, and action.
- Implement readiness logic that respects unresolved blockers.
- Validate findings against known review cases.

### Deliverables

- Academic review report.
- Severity-ranked findings.
- Readiness state and unresolved blocker list.
- Rubric/source traceability.

### Acceptance criteria

- Review output names the criterion and profile version used.
- Critical blockers cannot be hidden by a high aggregate score.
- Every finding points to a section or an explicit missing item.
- General academic rules and program-specific requirements remain distinguishable.
- The report does not claim to be an actual lecturer's verdict.

## 8. Phase 6 — Revision tracking and end-to-end pilot

### Work

- Implement revision tasks and proposal version history.
- Let students accept, edit, defer, or discuss a recommendation.
- Re-run affected validators after edits.
- Reopen findings when the revision does not resolve the issue.
- Test end-to-end journeys with students and academic reviewers.
- Compare AI review findings with human review and improve rubric configuration.

### Deliverables

- Revision workspace.
- Reviewed proposal package.
- End-to-end test report.
- Pilot evaluation and prioritized improvement list.

### Acceptance criteria

- Each finding can be traced to its revised or unresolved state.
- A changed upstream decision triggers downstream stale checks.
- Final package includes proposal, source list, citation audit, review report, and revision checklist.
- Students can explain the major research decisions in their own words.
- Human evaluation identifies both missed critical issues and false-positive critiques.

## 9. Suggested release gates

| Release | Capability | Exit gate |
|---|---|---|
| R0 | Academic profile and data foundation | One pilot profile validated against official documents |
| R1 | Student discovery and topic choice | No-title journey works with source provenance |
| R2 | Problem and method design | Alignment checks pass representative cases |
| R3 | Proposal Builder | Editable program-compliant draft and citation audit |
| R4 | Academic review | Review findings trace to rubrics and human evaluation |
| R5 | Revision and pilot | End-to-end journey and review-quality report |

Release gates are based on evidence and acceptance criteria, not calendar promises.

## 10. Evaluation plan

Create a small, anonymized evaluation set with:

- Students who have no research idea.
- Students with a broad interest but no research question.
- Students with a title that is not feasible.
- Students with misaligned questions and methods.
- Students with a partial proposal draft.
- Proposals with incorrect, missing, or unverifiable citations.

Measure:

- Completion of discovery and topic selection.
- Human assessment of topic relevance and feasibility.
- Alignment errors detected before and after the workflow.
- Citation metadata and source-traceability errors.
- Precision and recall of critical/major review findings against human reviewers.
- Rate of unsupported or fabricated claims (target: zero tolerated in release tests).
- Student ability to explain and defend the resulting decisions.
- Cost, latency, and failure rate per stage.

Use human academic reviewers for ground truth. The model must not grade itself as the only quality evaluation.

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Pilot guide or rubric is missing/outdated | Block profile activation until provenance and version are recorded |
| Model fabricates citations or gap claims | Source-ID-only citation contract, citation audit, qualified novelty language |
| Proposal sections contradict each other | Structured sections and deterministic alignment checks |
| Generic reviewer misses discipline-specific standards | Versioned program rubric and human review evaluation |
| Agent calls are expensive or slow | Bounded context, caching, stage reuse, usage tracking |
| Student over-relies on generated content | Explain reasoning, require decision confirmation, preserve student responsibility |
| Personal supervisor feedback is sensitive | Optional upload, explicit cloud consent, local storage, deletion controls |
| New schema breaks existing users | Additive migrations and regression tests against legacy databases |

## 12. Not in the first release

Do not build multi-program automation, campus SSO, multi-tenant hosting, lecturer dashboards, collaborative editing, autonomous submissions, model fine-tuning, or a vector database before the one-program journey is validated.
