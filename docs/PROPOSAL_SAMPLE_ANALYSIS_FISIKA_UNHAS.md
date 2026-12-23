# Anonymized Student Proposal Example — Fisika Unhas

## Purpose and authority

This document records an anonymized analysis of a 31-page student-supplied research-proposal draft from the Fisika / Elektronika dan Instrumentasi context at Universitas Hasanuddin.

**Status: observed student practice only.** It is not an approved department template, an official faculty policy, or a universal proposal standard. The university-wide SK Rektor 10438/2023 remains the primary source for final-thesis writing rules. The current Sarjana Fisika proposal guide, approved template, and proposal-stage rubric are still required.

The raw PDF is deliberately not stored in this public repository. The student's name and student identifier have also been omitted. Only the derived, anonymized structure and review lessons are retained.

## 1. Observed proposal structure

The example is organized as follows:

| Part | Sections observed |
|---|---|
| Front matter | Cover, table of contents, list of figures |
| Chapter I — Pendahuluan | 1.1 Latar Belakang; 1.2 Rumusan Masalah; 1.3 Tujuan Penelitian |
| Chapter II — Metode Penelitian | 2.1 Tempat dan Waktu; 2.2 Alat dan Bahan; 2.3 Metode Kerja |
| Method detail | Hardware design; software design; equipment testing; research flowchart; operating flowchart; system illustration; participant-data procedure; data-analysis techniques |
| End matter | Daftar Pustaka |

The example's Chapter II is particularly detailed. Its analysis subsections include preprocessing, time-domain analysis, frequency-domain analysis, sensor response, SNR, stability, repeatability, inter-beat interval extraction, comparison with ECG RR intervals, statistics/optimization, and IoT communication performance.

### Correct interpretation

This observed pattern can inform AVYRA's optional proposal-drafting suggestions for similar experimental/instrumentation topics. It must not be promoted to an official Sarjana Fisika outline without a current program/faculty document or confirmation by an authorized academic.

In particular, do not infer from one sample that every proposal must have exactly two chapters, exactly these headings, or the same number/arrangement of sections.

## 2. What the example demonstrates well

- The background develops a chain from the applied problem to prior research, the remaining gap, the planned investigation, and a proposed contribution.
- Research questions and objectives are itemized, allowing a direct alignment audit.
- The method identifies instruments, materials, specifications, functions, fabrication steps, acquisition/software flow, test setup, and data analysis.
- Controlled bench testing is distinguished from measurements involving human participants.
- The data-analysis plan names equations and metrics instead of saying only that data will be analyzed.
- Flowcharts and system illustrations help show the end-to-end measurement chain.
- The draft proposes comparison against a reference measurement method rather than relying only on a standalone sensor output.

These are useful quality practices, not institution-specific mandatory headings.

## 3. Reviewer test cases AVYRA should learn from this example

### A. Research logic and novelty

Check whether every research question maps to an objective and to a planned method/result. A claim that a study is novel merely because it uses more participants than prior work is insufficient by itself. Ask what scientific, measurement, algorithmic, or engineering contribution is new, and require comparison with the closest prior studies.

### B. Variables and experimental design

Require a clear list of:

- Independent variable(s), dependent response(s), and controlled variables.
- Experimental unit and observation unit.
- Number of participants/samples and rationale for sample size.
- Number of repeated measurements per participant and per condition.
- Randomization or counterbalancing of condition order where order effects may occur.
- Exclusion, invalid-run, missing-data, and outlier rules.

When a draft says “five repetitions” and also specifies multiple participants and multiple material conditions, ask exactly how those repetitions are nested. Do not infer the design.

### C. Instrumentation and calibration

For an instrument/sensor study, verify that the input measurand and output measurand are explicitly defined. A sensitivity claim should be grounded in a calibrated input quantity (for example displacement or acceleration) and a defined output quantity, not merely a change in source frequency unless that frequency-response metric is exactly what is intended.

Ask for the reference instrument, calibration procedure, range, resolution, uncertainty, mounting, contact force, and relevant environmental conditions. Require actual acquisition rate, timing accuracy/jitter, effective bandwidth, and anti-aliasing details where sampled signals are used.

### D. Signal processing and metrics

For SNR based on a power spectral density, specify the signal band, noise band, PSD estimator and settings, windowing/overlap, and integration procedure.

Stability and repeatability metrics such as standard deviation, coefficient of variation, and relative standard deviation require a well-defined response quantity. Ratios to the mean can be misleading when a filtered or centered signal has a mean near zero.

For peak/beat detection, define the fiducial point, matching tolerance, false positives, missed events, ectopic/invalid intervals, and exclusion rules. A detection-rate ratio by itself does not describe false-positive detections.

### E. Reference-method validation

Distinguish association from agreement. Pearson correlation describes linear association; it does not establish agreement between two measurement methods. For Bland–Altman analysis, define paired observations, bias, limits of agreement, confidence intervals, and checks for proportional bias.

Explain the synchronization method between devices and how individual events/intervals are paired. Do not assume that two instruments are synchronized merely because both record during the same session.

### F. Statistical analysis

For repeated-measures designs, check whether the planned test matches the within-subject structure and whether the assumptions are addressed. If using repeated-measures ANOVA, specify sphericity testing and an appropriate correction where necessary. For nonparametric alternatives, define the post-hoc procedure and multiplicity correction. Sample-size rationale and effect-size reporting should be considered.

### G. Engineering optimization

When several metrics determine an “optimum” configuration, predefine the decision rule. Explain whether a primary metric, constraints, weighted score, Pareto trade-off, or multi-criteria decision method will be used. A statistically significant difference alone does not establish the best engineering configuration.

### H. IoT and software-system performance

For latency and packet-delivery metrics, define timestamp source, clock synchronization or round-trip measurement, packet identifiers, payload size, test duration, sampling/transmission cadence, retry behavior, and packet deduplication. Separate sensor/acquisition timing from network latency.

### I. Human participants, ethics, and privacy

For research involving people, ask about prior ethics approval, informed consent, recruitment, inclusion/exclusion, participant burden, data minimization, access control, de-identification, storage, retention, and withdrawal procedure. AVYRA must not imply that a proposal is ready for human data collection before required ethics approval is obtained.

A measurement prototype should not be described as a diagnostic medical device or as clinically validated unless the relevant validation and authorization actually exist.

### J. Citation and schedule integrity

Check that every in-text citation appears in the reference list and every reference-list entry is actually cited (unless the chosen style explicitly permits otherwise). Resolve ambiguous same-author/same-year suffixes and verify DOI/title/author/year metadata.

The supplied sample cites Javaid et al. (2017) in the interval-extraction discussion but no matching reference-list entry is visible. It also uses Agustiyanto et al. (2025) without always distinguishing the 2025a/2025b entries. These are concrete Citation Auditor test cases.

A timeline in a proposal must be checked against the current date. The example lists April–August 2026; that schedule is already past as of December 2026 and must not be reused without revision.

## 4. Proposed AVYRA handling

| AVYRA component | How to use the example |
|---|---|
| Proposal Writer | Offer a flexible, optional outline for a similar experimental/instrumentation project; preserve official-template authority above sample practice |
| Research Design Agent | Ask for variables, experimental units, repetitions, controls, calibration, and sampling rationale |
| Methodology Reviewer | Test whether instruments, procedures, signal processing, and statistics are reproducible |
| Safety/Ethics Reviewer | Detect human-participant, laboratory, electrical, optical, and data-privacy approval needs where applicable |
| Citation Auditor | Check in-text/reference-list consistency, same-year suffixes, DOI, and metadata |
| Document Reviewer | Inspect alignment, diagrams, equation labels, units, numbering, and language |
| Test suite | Use the issues in Section 3 as anonymized regression cases for reviewer behavior |

## 5. Source hierarchy and guardrails

AVYRA should resolve conflicting guidance in this order:

1. Applicable current regulations and official Universitas Hasanuddin rules.
2. Current approved Faculty/Department/Study Program guide, proposal template, and assessment rubric.
3. Explicit, current supervisor instructions supplied by the student (clearly marked as supervisor-provided context).
4. Anonymized examples of prior student work, including this sample.
5. General academic conventions.

A lower-level example must never override a higher-level official rule. If sources conflict or the authority is unclear, the reviewer should flag the conflict and request human confirmation rather than inventing a rule.

## 6. Unresolved institutional items

- Current approved proposal structure and template for Program Studi Sarjana Fisika, FMIPA, Unhas.
- Proposal-seminar rubric and stage-specific assessment weights.
- Locally selected citation/reference style for proposals.
- Current laboratory access, human-research, electrical/optical safety, and data-protection procedures.

Until these are obtained, AVYRA must display proposal-format compliance as **unverified**.
