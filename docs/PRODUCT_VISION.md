# Product Vision and MVP Scope

## 1. Product definition

**AVYRA is an AI Research Supervisor for university students.** It guides a student from an unclear interest to a defensible research-proposal draft through guided discovery, evidence-based topic validation, research design, proposal writing, critical review, and revision.

The product is not a journal-search chatbot and not a one-click proposal generator. It is a persistent learning and decision workflow in which the student understands why a topic, claim, theory, method, or revision is recommended.

## 2. Student problem

Students may begin with one or more of these situations:

- They do not know what research topic to choose.
- They have an interest but cannot turn it into a researchable problem.
- They have a title but do not know whether it is feasible or sufficiently grounded.
- Their background section, research gap, questions, and objectives do not align.
- They choose a method because it is popular rather than because it fits the question and available data.
- They struggle to locate and evaluate literature.
- They need critical feedback before meeting their actual supervisor.

AVYRA should lower the entry barrier without removing the student's responsibility to make and defend research decisions.

## 3. Primary user and initial scope

Primary user: an undergraduate student preparing a final-project or thesis proposal.

Initial deployment: one pilot field, **Fisika Elektronika dan Instrumentasi**. This is a discipline-level profile for the first vertical slice, not an assertion that every institution uses this exact name as a formal study-program title. Institution, faculty, department/program, degree level, official proposal structure, and current rubric remain configurable and must be supplied from the student's campus documents.

MVP output:

- An editable proposal draft containing Chapters I–III, or the equivalent structure required by the selected institution.
- A source list and citation-integrity report.
- An academic review report with severity-ranked findings.
- A revision checklist and project decision history.

The exact section names, sequence, page/format requirements, and minimum reference rules must come from the pilot program's official documents.

## 4. Student experience principles

1. **Start from the student's current state.** Offer paths for no idea, an area of interest, an existing title, or an existing draft.
2. **Converse before demanding forms.** Ask one useful question at a time and explain why it matters.
3. **Show choices and trade-offs.** Present a small set of topic directions with their assumptions, evidence, risks, and data requirements.
4. **Keep the student in control.** Require confirmation for the selected topic, research questions, scope, and methodology.
5. **Teach through critique.** Each review finding explains what is wrong, why it matters, and how to improve it.
6. **Remember the research journey.** Preserve accepted decisions, evidence, revisions, and unresolved issues.
7. **Be honest about uncertainty.** Clearly distinguish source-supported facts, model suggestions, and missing evidence.

## 5. Product stages

| Stage | Student question | AVYRA outcome |
|---|---|---|
| Discovery | What could I research? | Interest, capability, resource, and constraint profile |
| Topic exploration | Which directions are worth exploring? | A shortlist of scoped research directions |
| Topic validation | Is this topic defensible and feasible? | Evidence-backed topic assessment and student choice |
| Problem formulation | What exactly is the research problem? | Background argument, gap, scope, questions, and objectives |
| Research design | How can I answer the question? | Justified methodology and alignment matrix |
| Proposal drafting | How do I write the proposal? | Editable program-aligned draft |
| Academic review | What would a critical reviewer challenge? | Rubric-based findings and readiness summary |
| Revision | What should I fix first? | Tracked revision tasks and a reviewed draft version |

## 6. Hybrid personalization model

Each project uses an immutable snapshot of its active academic-profile version for reproducibility.

### Layer A — General academic baseline

- Clarity and significance of the problem.
- Strength and traceability of literature evidence.
- Explicit and qualified research-gap reasoning.
- Alignment of questions, objectives, method, data, and analysis.
- Feasibility of scope and resources.
- Ethical, privacy, and safety considerations where relevant.
- Academic language, structure, and citation integrity.

### Layer B — Pilot-field and institution-specific expectations

The initial discipline baseline is Fisika Elektronika dan Instrumentasi. It includes candidate research areas such as sensors and transducers; measurement systems and metrology; analog/digital electronics and signal conditioning; data acquisition and embedded instrumentation; signal processing; experimental characterization; calibration and uncertainty analysis; modeling and simulation; and measurement-centered monitoring/control.

This baseline is a menu, not a mandatory checklist for every thesis. A theory or simulation study must not be forced to specify hardware it does not use. An instrument-development study must be reviewed more deeply on measurement principles, calibration, uncertainty, validation, and safety.

Institution-specific requirements still come from the official proposal guide, assessment rubric, approved template, citation rules, and methodology guidance. These documents must be versioned and take precedence over the draft discipline baseline.

### Layer C — Student-provided supervisor context

Students may optionally provide written feedback, a review checklist, or examples that they are permitted to share. AVYRA may use this as project context, label its provenance, and distinguish it from official program policy. It must not imitate a named person or imply that it knows a real lecturer's private preferences.

### Conflict handling

Institutional official documents are the default authority for formal requirements. Program rubrics are used to interpret assessment expectations. General academic defaults fill gaps only when no governing rule is available. Student-provided supervisor preferences are treated as additional context and any conflict is surfaced for confirmation.

### Pilot-field feasibility questions

For Fisika Elektronika dan Instrumentasi, topic exploration should ask about the phenomenon and measurand, expected measurement range, sensor or measurement principle, available reference instruments, calibration access, resolution/accuracy needs, signal-conditioning and acquisition needs, laboratory access, equipment/software, safety, budget, and project duration. These questions are conditional: AVYRA asks only what is relevant to the student's selected research direction.

## 7. Topic selection criteria

The topic validator should explain, not merely score:

- Relevance to the selected study program.
- Significance of the practical or theoretical problem.
- Scope clarity and researchability.
- Availability and quality of relevant literature.
- Feasibility of collecting data or obtaining a dataset.
- Student capability, time, equipment, budget, and access.
- Methodological suitability.
- Novelty or contribution supported by comparison with prior work.

A low number of search results is not sufficient evidence of novelty. Novelty claims must be qualified by the search coverage, comparison set, and limits of available sources.

## 8. Definition of the proposal output

The proposal package should contain:

1. Editable DOCX document following the active program template.
2. Structured section content saved independently of the DOCX export.
3. Bibliography with DOI/URL and source provenance where available.
4. Citation audit indicating missing references, unmatched in-text citations, and unverified metadata.
5. Review report showing criteria, findings, severity, and supporting rationale.
6. Revision checklist showing open, addressed, and re-opened findings.
7. Readiness summary with unresolved blockers and limitations.

The final wording and chapter structure are program-profile driven. If a required student fact or research decision is missing, preserve a visible placeholder rather than inventing it.

## 9. MVP non-goals

- Supporting every study program at launch.
- Guaranteeing supervisor acceptance or seminar approval.
- Replacing a real academic supervisor or institution's authority.
- Writing fabricated field results, experiments, or data.
- Automatic submission to a campus system.
- Training or fine-tuning a private model for each lecturer.
- A multi-tenant SaaS platform, team collaboration, or role-based campus administration.
- An autonomous agent swarm with unrestricted tool access.
- A vector database before retrieval quality needs are established.

## 10. Success measures

Evaluate the MVP using both product and academic-quality measures:

- A student with no title can complete discovery and make an informed topic choice.
- Topic assessments expose assumptions, missing evidence, and feasibility risks.
- Research questions, objectives, data, methods, and analysis remain aligned.
- Every citation in the generated proposal resolves to a stored source record or is explicitly marked unverified.
- Critical review findings are actionable and traceable to a rubric criterion or source.
- A student can revise a finding and see whether the new text resolves it.
- Pilot students can explain and defend the decisions reflected in their draft.

Use lecturer or supervisor review of anonymized pilot outputs to measure agreement and identify rubric gaps. Do not use an AI-generated readiness score as the sole measure of quality.

## 11. Decisions still required before the pilot

- Confirm the institution, faculty, formal department/program name, and degree level; do not infer them from the field label.
- Obtain the current official proposal guide, assessment rubric, template, citation rules, laboratory safety rules, and relevant methodology guidance.
- Confirm whether the pilot output is exactly Chapters I–III or another local structure.
- Agree on sample proposals or anonymized examples that may legally be used to test formatting and review behavior.
- Identify lecturers or academic reviewers willing to evaluate a small set of anonymized outputs.
