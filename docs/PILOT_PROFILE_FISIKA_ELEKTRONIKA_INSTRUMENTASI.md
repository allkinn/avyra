# Pilot Academic Profile: Fisika Elektronika dan Instrumentasi

## Status and authority

**Profile ID:** \`fisika-elektronika-instrumentasi\`  
**Version:** \`0.1.0-draft\`  
**Status:** Draft discipline baseline; pending institution mapping  
**Selected pilot field:** Fisika Elektronika dan Instrumentasi

This profile records the pilot field selected for AVYRA. It is **not yet an official curriculum, study-program identity, accreditation standard, or institutional proposal rubric**. The formal institution, faculty, department/program name, degree level, proposal structure, assessment criteria, and citation style have not been provided. Do not infer them from the field label.

Machine-readable starting configuration: [\`profiles/fisika-elektronika-instrumentasi.v1.json\`](../profiles/fisika-elektronika-instrumentasi.v1.json).

## 1. Scope of the discipline profile

The profile helps AVYRA recognize research directions in:

- Sensor and transducer characterization.
- Measurement systems, metrology, calibration, and uncertainty.
- Analog/digital electronics and signal-conditioning circuits.
- Data acquisition, embedded systems, and instrument automation.
- Signal processing, filtering, noise analysis, and measurement-data interpretation.
- Experimental physics and instrument validation.
- Modeling, simulation, and computational/theoretical work.
- Control or monitoring where measurement is central to the research question.

This is a menu of possible directions, not a required list of topics. A thesis may focus on one area or combine several.

## 2. Research-design families

| Family | Typical emphasis | Hardware-specific review |
|---|---|---|
| Experimental characterization | Measurand, setup, controls, calibration, uncertainty | Required when instruments/sensors are used |
| Instrument development | Measurement principle, circuit/system architecture, calibration, validation, safety | Required |
| Measurement-system validation | Reference instrument, traceability, error, repeatability | Required |
| Signal processing | Signal source, acquisition assumptions, sampling, noise, algorithm evaluation | Conditional |
| Embedded and DAQ | Sensor interface, ADC, sampling, firmware, timing, test procedure | Required |
| Modeling and simulation | Physical assumptions, governing equations, parameters, numerical method, validation | Not automatically required |
| Theoretical/computational | Derivation, assumptions, numerical/computational procedure, comparison with references | Not required |
| Field measurement | Field protocol, environment, reference, calibration, uncertainty, permissions | Conditional |

Do not force hardware specifications onto a theory-only or simulation-only project. Conversely, an instrument-development proposal cannot omit the measurement principle and validation plan.

## 3. Discovery conversation

The Discovery Agent should ask one useful question at a time. The following are information areas, not a form that must be shown all at once:

1. **Interest:** Which physical phenomenon or measurement problem attracts the student?
2. **Measurand:** What quantity is to be measured, characterized, monitored, or explained?
3. **Research mode:** Experiment, instrument development, signal processing, embedded/DAQ, modeling/simulation, or a combination?
4. **Resources:** Which laboratory, sensor, reference instrument, electronics components, microcontroller/DAQ, software, or dataset can the student actually access?
5. **Constraints:** Time, budget, technical skills, supervisor/lab availability, access permissions, and safety constraints?

The agent must record unknowns rather than assume the student has access to a laboratory or equipment.

## 4. Methodology review checklist

Apply only the checks that match the selected research-design family.

### Measurement and sensor checks

- Is the measurand clearly defined, with unit and expected range?
- Is the measurement principle physically justified?
- Is the sensor/transducer appropriate for the range and operating conditions?
- Are sensitivity, resolution, accuracy, linearity, hysteresis, response time, and environmental limits relevant and specified?
- Is there a suitable reference instrument or standard?

### Electronics and acquisition checks

- Is the signal-conditioning chain explained?
- Are noise, grounding, shielding, bandwidth, and loading effects considered where relevant?
- Are ADC resolution, sampling rate, quantization, timing, and data storage adequate for the phenomenon?
- Are microcontroller, FPGA, interface, and firmware choices justified by requirements rather than popularity?

### Calibration, error, and uncertainty

- Is the calibration procedure stated and repeatable?
- Is the reference instrument/standard identified, including available traceability information?
- Are systematic and random error sources discussed?
- Is an uncertainty budget or justified uncertainty analysis needed for the measurement claims?
- Are repeatability and reproducibility distinguished where applicable?

### Experimental validation

- Are test cases, operating conditions, and controls defined?
- Is there a comparison to a reference instrument, baseline, analytical expectation, or established method?
- Are performance metrics and acceptance criteria defined before interpreting results?
- Can another student reproduce the setup and procedure from the proposed description?

### Theory and simulation alternative

For a theory/simulation project, evaluate model assumptions, governing equations, boundary and initial conditions, parameter sources, numerical method, convergence or sensitivity analysis, and validation against analytical solutions, experiments, or credible published reference data.

### Safety, ethics, and permissions

Where applicable, require a risk assessment for electrical shock, high voltage/current, stored energy, hot components, lasers/optical radiation, chemicals, rotating machinery, or other laboratory hazards. Check isolation, current/voltage limits, protective equipment, safe operating procedures, supervision, and lab permission. Do not provide or infer an unsafe test procedure.

## 5. Draft discipline-review rubric

This is a **provisional review aid**, not an official score from a university. The discipline-specific criteria sum to 100% internally. The hybrid review model combines the general academic baseline (55%) and discipline baseline (45%). Optional supervisor feedback is qualitative context and does not silently change weights.

| Criterion | Weight | Core review question |
|---|---:|---|
| Problem significance and scope | 8% | Is the problem researchable and appropriately bounded? |
| Literature and gap evidence | 10% | Are claims supported by relevant prior work and a transparent search? |
| Question/objective alignment | 8% | Do the questions and objectives match the intended contribution? |
| Physical/theoretical foundation | 8% | Are the physics, concepts, and models appropriate? |
| Measurement principle and sensor fit | 10% | Is the measurement principle and sensor choice justified? |
| Electronics/instrument architecture | 10% | Is the signal and acquisition architecture sufficient for the task? |
| Calibration and traceability | 8% | Can the measurement be calibrated and compared appropriately? |
| Error and uncertainty analysis | 8% | Are important error sources and uncertainty treated? |
| Experimental protocol | 8% | Are controls, test cases, and operating conditions reproducible? |
| Data analysis and metrics | 8% | Can the analysis answer the research question? |
| Validation and reproducibility | 8% | Is there a credible validation/comparison strategy? |
| Feasibility, safety, and ethics | 6% | Are resources, permissions, risks, and constraints addressed? |

A criterion can be marked **not applicable** only with a recorded reason tied to the research-design family. The remaining applicable weights must be re-normalized transparently. A weighted score never overrides an unresolved critical finding.

## 6. Hybrid review priority

1. Official current institutional rules and the approved template govern formal structure and submission requirements.
2. The official assessment rubric governs institution-specific assessment criteria.
3. This field profile provides a provisional discipline lens where official documents are silent.
4. General academic principles cover coherence, evidence, feasibility, and research integrity.
5. Student-provided supervisor feedback may add context, but it must be labeled as student-provided and cannot impersonate or claim to reproduce a real lecturer.

## 7. Required documents to activate the profile

Before this draft becomes the active campus-specific profile, obtain:

- Institution and faculty identity.
- Formal study-program/concentration name and degree level.
- Current proposal guide and chapter structure.
- Official assessment rubric.
- Approved proposal template.
- Citation and bibliography rules.
- Laboratory access and safety guidance.
- Any methodology guidance or anonymized examples that may be used lawfully.

Record each document's title, issuing unit, version/effective date, source, and content hash. When a rule changes, create a new profile version; do not silently rewrite the one used by an existing project.

## 8. Pilot acceptance tests

The first field-profile tests should include at least:

- A sensor-characterization topic with a measurand, range, calibration, and uncertainty plan.
- An instrument-development topic with a justified circuit/signal chain and validation against a reference.
- A signal-processing topic where sampling and noise are central.
- A simulation-only topic that is **not** incorrectly penalized for lacking hardware details.
- A topic requiring laboratory or electrical safety review.
- A topic with insufficient access to equipment, where feasibility warnings are raised rather than invented resources.

The profile is ready for pilot use only after these cases and the official campus documents have been reviewed by a human academic in the field.
