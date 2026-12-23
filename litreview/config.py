from __future__ import annotations

from datetime import date

APP_NAME = "AVYRA"
DB_PATH = "data/litreview.db"
PDF_DIR = "data/pdfs"

# Initial research clusters based on the supplied TA direction.
# The user can edit these clusters and queries from the application.
DEFAULT_CLUSTERS = [
    {
        "name": "DC Power System",
        "description": "DC microgrid, dual-source DC bus, source sharing, load shedding, source failure",
        "keywords": [
            "dc microgrid", "dc bus", "dual source", "source sharing", "power management",
            "load shedding", "source failure", "dc power system"
        ],
        "methods": ["droop control", "energy management system", "supervisory control", "load shedding"],
        "queries": [
            '"dc microgrid" AND "load shedding"',
            '"dual source" AND "dc bus" AND microgrid',
        ],
    },
    {
        "name": "Battery Modeling",
        "description": "Battery equivalent circuit, SLA/AGM battery behavior, parameter identification, discharge characteristics",
        "keywords": [
            "battery model", "equivalent circuit model", "thevenin model", "state of charge",
            "parameter identification", "agm battery", "lead acid battery", "discharge characteristics"
        ],
        "methods": ["thevenin equivalent circuit", "parameter estimation", "state of charge estimation"],
        "queries": [
            '"lead acid battery" AND "equivalent circuit model"',
            'battery parameter identification AND discharge model',
        ],
    },
    {
        "name": "Fault Diagnosis",
        "description": "Sensor faults, relay faults, residual analysis, finite-state machines, multi-fault diagnosis",
        "keywords": [
            "fault diagnosis", "sensor fault", "sensor failure", "sensor freeze", "relay fault",
            "stuck relay", "residual analysis", "finite state machine", "fault detection"
        ],
        "methods": ["residual-based diagnosis", "finite state machine", "fault detection and isolation"],
        "queries": [
            '"fault diagnosis" AND "dc microgrid"',
            '"residual-based" AND "sensor fault" AND power system',
        ],
    },
    {
        "name": "Anomaly Detection",
        "description": "Unsupervised anomaly detection, Isolation Forest, model-based residuals, electrical system monitoring",
        "keywords": [
            "anomaly detection", "isolation forest", "unsupervised learning", "residual detection",
            "electrical monitoring", "power system monitoring", "outlier detection"
        ],
        "methods": ["isolation forest", "one-class svm", "unsupervised learning", "residual-based detection"],
        "queries": [
            '"isolation forest" AND "power system"',
            '"anomaly detection" AND "dc microgrid"',
        ],
    },
    {
        "name": "LLM Supervisory Control",
        "description": "LLM agents for supervisory control, safe AI, runtime assurance, guardrails, deterministic fallback",
        "keywords": [
            "large language model", "llm agent", "supervisory control", "runtime assurance",
            "safety guard", "safe reinforcement learning", "deterministic fallback", "microgrid control"
        ],
        "methods": ["llm agent", "runtime assurance", "safety shield", "rule-based fallback", "tool calling"],
        "queries": [
            '"large language model" AND "microgrid" AND control',
            '"llm agent" AND "energy management" AND safety',
        ],
    },
]

RELEVANCE_WEIGHTS = {
    "topic": 0.30,
    "method": 0.25,
    "object": 0.20,
    "variables": 0.15,
    "recency": 0.10,
}

EVIDENCE_WEIGHTS = {
    "experimental_design": 0.25,
    "experimental_validation": 0.25,
    "method_clarity": 0.20,
    "reproducibility": 0.15,
    "publication_traceability": 0.15,
}


def default_date_window(today: date | None = None, years: int = 5) -> tuple[date, date]:
    end = today or date.today()
    # A rolling five-year window, aligned to the same calendar day.
    try:
        start = end.replace(year=end.year - years)
    except ValueError:  # February 29
        start = end.replace(year=end.year - years, day=28)
    return start, end
