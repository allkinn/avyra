# AVYRA Research Journey — Product Workflow

AVYRA must not assume a student arrives with a research title, proposal, or PDF. The default first experience is a conversation. Documents are optional later inputs, for example an existing draft, a supervisor's marked-up file, or an official template.

## End-to-end flow
~~~mermaid
flowchart TD
  A[Open workspace] --> B{Existing project?}
  B -- No --> C[Start conversation]
  B -- Yes --> D[Resume project]
  C --> E[Discovery chat]
  D --> E
  E --> F[Interests, skills, methods, resources, budget, time, constraints]
  F --> G[Research and literature exploration]
  G --> H[Ranked topic alternatives with feasibility]
  H --> I[Student chooses or refines]
  I --> J[Concept note for supervisor]
  J --> K[Supervisor feedback recorded by student]
  K --> L{Supervisor decision}
  L -- Changes requested --> M[Proposed revision]
  M --> J
  L -- Approved --> N[Topic approval recorded]
  N --> O[Evidence synthesis]
  O --> P[Proposal Chapters I-III]
  P --> Q[Academic review and revision loop]
~~~

## Discovery conversation
Ask one useful question at a time, reusing prior answers:
- Interests and physical phenomena the student finds compelling.
- Skills, courses, lab experience, electronics, coding, measurement, statistics, and writing.
- Preference for experiments, simulation, theory, prototype, field measurement, or mixed methods.
- Actual laboratory, equipment, sensor, reference instrument, software, dataset, participant, and permission access.
- Approximate feasible budget, not sensitive financial details.
- Timeline, semester milestone, weekly availability, and duration.
- Constraints around access, safety, ethics, privacy, travel, supervisor directions, or topics to avoid.

Allow "I don't know yet". Unknowns must remain unknown; do not infer student ability or resources.

## Research exploration
After discovery, search scholarly literature and recommend a small shortlist. Every option explains its problem, relevance to the student, evidence and DOI/source links, research object, variables, candidate method, equipment/access, budget/time assumptions, risks, and qualified gap statement. Students choose or refine; AI never chooses the final topic.

## Supervisor approval loop before proposal writing
Prepare a concise concept note with provisional topic, problem, early evidence, research question/objective, high-level method, required resources, feasibility, and risks. The student takes it to the human supervisor outside AVYRA.

For each round:
1. Store supervisor notes and the round number.
2. Translate feedback into discrete revision tasks.
3. Show proposed changes; let the student accept, edit, or reject.
4. Revise the concept note and revalidate affected claims.
5. Resubmit to the supervisor.
6. Preserve the entire feedback and revision history.
7. Repeat until the student reports real supervisor approval.

Only the student can report an external decision. AVYRA labels it student-reported; it never auto-approves a topic from an AI score.

## Proposal generation after approval
Only after topic approval is recorded may the Proposal Builder start. Target output is Bab I–III or the exact approved program equivalent. Chapter II structure must follow the current program proposal template. The Unhas 2023 guide available to AVYRA covers final thesis writing, not the current Sarjana Fisika proposal template.

## Evidence and privacy
- Cite only retrieved source records with verified metadata.
- Distinguish established findings, hypotheses, proposed methods, and unknowns.
- Never fabricate DOI, data, experiments, calibration, or findings.
- Human supervisor decisions outrank AI.
- No external submission/contact without explicit student action.
- Keep project data local by default; disclose and request consent before sending documents to an external LLM.

## Implementation status
Implemented now: conversation-first welcome, deterministic guided discovery, per-project chat persistence, topic brief submission, numbered supervisor feedback rounds, resubmission status, student-reported approval, and a proposal start gate.

Still to build: adaptive LLM discovery, literature-backed ranked topic suggestions, AI feedback-to-edit transformation, topic brief version diff, Proposal Builder with citations/DOCX, and full proposal review loop. The current discovery is a guided deterministic sequence, not yet a fully generative agent.
