# Architecture

AVYRA is a local-first Streamlit application backed by SQLite. The UI entry point is app.py; research logic lives in the litreview package.

## Runtime modules

| Module | Responsibility |
|---|---|
| analyzer.py | Heuristic and optional LLM-assisted research profile extraction |
| config.py | Product constants, default research clusters, scoring weights, date window |
| db.py | SQLite schema, compatibility migrations, search run and paper persistence |
| document.py | PDF/DOCX/TXT extraction and page-aware PDF text preparation |
| exporters.py | DataFrame, XLSX, CSV, and BibTeX serialization |
| llm.py | Optional OpenAI-compatible JSON Chat Completions client |
| paper_analysis.py | Full-text analysis prompt and evidence verification orchestration |
| scoring.py | Relevance components, quote verification, evidence score aggregation |
| sources.py | OpenAlex, Crossref, Semantic Scholar requests and deduplication |

## Data flow

1. The proposal is converted into text locally.
2. A research profile is produced heuristically or with an explicitly enabled LLM.
3. The user reviews the profile and its clusters and queries.
4. Queries are sent to enabled scholarly metadata providers.
5. Provider records are normalized and deduplicated.
6. Per-paper relevance calculations are stored alongside each search run.
7. Optional article PDFs are stored under data/pdfs/ and referenced in SQLite.
8. An explicitly requested LLM analysis receives extracted PDF text and page labels.
9. Returned quotations are matched against the corresponding extracted page before evidence-score aggregation.
10. Users export library data for further manual review.

## Design principles

- Local-first processing for source files and metadata.
- Opt-in cloud processing for proposal and paper contents.
- Provenance through provider names, DOI, URLs, query text, and page references.
- Explainability through relevance components and matched terms.
- Conservative evidence scoring: unverified quotations do not contribute.
- Human oversight: AVYRA prioritizes papers; it does not decide what a researcher must cite.

## Persistence

The database remains data/litreview.db for continuity with the initial MVP. Imported PDFs live under data/pdfs/. These are local runtime files and must not be committed.
