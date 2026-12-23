<div align="center">
  <img src="assets/avyra-wordmark.svg" alt="AVYRA — Autonomous Research Intelligence" width="520" />
  <h3>Discover deeply. Decide with evidence.</h3>
  <p>Autonomous research intelligence for scholarly discovery, paper screening, and evidence-grounded literature analysis.</p>
</div>

<p align="center">
  <img src="https://img.shields.io/badge/status-active%20development-62E6D0?style=flat" alt="Active development" />
  <img src="https://img.shields.io/badge/python-3.11%2B-8AA9FF?style=flat&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/interface-Streamlit-FF4B4B?style=flat&logo=streamlit&logoColor=white" alt="Streamlit" />
  <img src="https://img.shields.io/badge/storage-SQLite-003B57?style=flat&logo=sqlite&logoColor=white" alt="SQLite" />
</p>

> **AVYRA is an early-stage research tool, not an automated authority on scientific quality.** Its scores help prioritize human screening. Always verify source records, article status, methods, and claims before citing a paper.

## What AVYRA does

AVYRA turns a research proposal into a structured literature-discovery workflow:

1. Understand the research brief — extract a topic profile from PDF, DOCX, or TXT.
2. Build discovery queries — use configurable research clusters and search strings.
3. Search scholarly indexes — retrieve publication records from OpenAlex, Crossref, and Semantic Scholar.
4. Consolidate and screen — normalize DOI values, deduplicate records, apply a publication-date window, and retain source provenance.
5. Prioritize reading — calculate an explainable relevance score from metadata and available abstracts.
6. Inspect full text — import a lawfully obtained paper PDF and optionally analyze it with an OpenAI-compatible LLM endpoint.
7. Ground evidence — verify model-proposed quotations against extracted PDF page text before using them in the evidence score.
8. Export research records — generate XLSX, CSV, and BibTeX files.

## Current capabilities

| Capability | Current implementation |
|---|---|
| Research brief import | PDF, DOCX, TXT |
| Topic profiling | Local heuristic extraction; optional LLM-assisted extraction |
| Research clusters | Five editable initial clusters |
| Scholarly discovery | OpenAlex, Crossref, Semantic Scholar |
| Publication window | User-selectable start and end dates |
| Record consolidation | DOI normalization and exact normalized-title fallback |
| Relevance ranking | Weighted score with matched-term explanations |
| Reading shortlists | Top 20, Top 10, Top 5 |
| Full-text import | User-supplied PDF with a text layer |
| AI paper analysis | Optional OpenAI-compatible Chat Completions endpoint |
| Evidence verification | Quote/page matching against extracted PDF text |
| Evidence score | Only calculated when at least three dimensions have verified evidence |
| Exports | XLSX, CSV, BibTeX |
| Persistence | Local SQLite database and local PDF storage |

## Architecture

~~~mermaid
flowchart TD
    A[Research proposal PDF / DOCX / TXT] --> B[Research Topic Analyzer]
    B --> C[Research profile and query clusters]
    C --> D1[OpenAlex]
    C --> D2[Crossref]
    C --> D3[Semantic Scholar]
    D1 --> E[Normalize and deduplicate]
    D2 --> E
    D3 --> E
    E --> F[Date screening and relevance ranking]
    F --> G[(SQLite library and search history)]
    G --> H[Top 20 / Top 10 / Top 5]
    G --> I[Imported paper PDF]
    I --> J[Optional LLM paper analysis]
    J --> K[Page-quote verification]
    K --> L[Evidence summary and exports]
~~~

## Quick start

### Requirements

- Python 3.11 or later.
- Internet access for scholarly metadata APIs.
- An LLM API key is optional. Discovery and relevance ranking work without it.

### Arch Linux / Linux

~~~bash
git clone https://github.com/allkinn/avyra.git
cd avyra
chmod +x start.sh
./start.sh
~~~

### Windows PowerShell

~~~powershell
git clone https://github.com/allkinn/avyra.git
cd avyra
.\start.ps1
~~~

Open the local Streamlit URL, usually http://localhost:8501.

## Configuration

Copy .env.example to .env and edit it locally:

~~~dotenv
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=

CONTACT_EMAIL=
OPENALEX_API_KEY=
SEMANTIC_SCHOLAR_API_KEY=
~~~

| Variable | Purpose | Required? |
|---|---|---|
| LLM_API_KEY | Authenticates with an OpenAI-compatible LLM provider | No |
| LLM_BASE_URL | Provider API base URL | No; defaults to OpenAI |
| LLM_MODEL | Model identifier supported by the provider | No |
| CONTACT_EMAIL | Contact identifier for scholarly API requests | No |
| OPENALEX_API_KEY | OpenAlex API key | No |
| SEMANTIC_SCHOLAR_API_KEY | Semantic Scholar API key | No |

The LLM endpoint must support Chat Completions. AVYRA requests JSON output and retries without the response_format parameter when a compatible provider rejects it. ChatGPT subscriptions and API usage are separate products; check provider API pricing before enabling AI features.

## How to use AVYRA

1. Open Research Profile and upload a research proposal.
2. Review and correct the extracted topic, objective, object, methods, variables, keywords, and clusters.
3. Open Discovery, select a publication window and providers, and review the generated queries.
4. Run the search. A failed provider does not invalidate records returned by successful providers.
5. Inspect ranked records in Library and review the matched-term explanations.
6. Obtain PDFs through legitimate Open Access or institutional access. Import them under Evidence Review.
7. Enable an LLM provider only when ready to send a proposal excerpt or selected paper text for analysis.
8. Export records as XLSX, CSV, or BibTeX.

## Scoring methodology

AVYRA intentionally separates relevance from evidence quality.

### Relevance score

| Component | Weight |
|---|---:|
| Topic match | 30% |
| Method match | 25% |
| Object/system match | 20% |
| Variable/metric match | 15% |
| Publication recency | 10% |

The score is computed from available title, abstract, venue, year, and research-profile terms. It is a lexical screening heuristic, not a calibrated probability or peer-review assessment.

### Evidence quality score

| Dimension | Weight |
|---|---:|
| Experimental design | 25% |
| Experimental validation | 25% |
| Method clarity | 20% |
| Reproducibility | 15% |
| Publication traceability | 15% |

The LLM proposes ratings and supporting page quotations. AVYRA verifies each quotation against extracted PDF text. The score is withheld unless at least three dimensions have a verified quotation. Quote presence does not prove that the quotation logically justifies the score, and model ratings are not calibrated against expert reviewers.

See docs/SCORING_METHODOLOGY.md for the full method and limitations.

## Data sources and access boundaries

- OpenAlex provides scholarly work metadata and abstracts where indexed.
- Crossref provides DOI registration metadata and bibliographic records.
- Semantic Scholar provides paper metadata, abstracts, citation counts, and Open Access PDF links where available.
- ScienceDirect is not directly integrated as an API search provider. Download articles using legitimate institutional access and import PDFs into AVYRA.

API metadata search does not grant subscription full-text access. AVYRA does not bypass publisher paywalls or institutional access controls. See docs/DATA_SOURCES.md.

## Privacy and security

- .env, databases, PDFs, exports, and local secrets are excluded from Git by default.
- The proposal is processed locally unless the user explicitly enables LLM-assisted profiling.
- An imported paper is sent to the configured LLM endpoint only when full-text AI analysis is explicitly run.
- Provider error messages are sanitized to avoid logging request URLs that may contain API keys.
- Do not commit research documents, copyrighted article PDFs, API keys, or private exports.

Read docs/SECURITY.md before enabling cloud LLM analysis or publishing a fork.

## Known limitations

- Heuristic proposal extraction is lightweight; inspect and correct the profile before searching.
- Query generation is cluster-based and requires user review. It is not a fully autonomous multi-agent planner.
- Provider coverage, metadata quality, date precision, and rate limits vary.
- Exact-title deduplication can miss near-duplicates or merge unusual title variants.
- Full-text analysis requires a PDF with an extractable text layer. OCR is not included.
- Citation-network expansion, systematic-review protocol management, and research-gap automation are not yet implemented.
- Retraction indicators depend on provider metadata and should be verified against publisher records.
- SQLite is intended for a single-user desktop workflow, not concurrent multi-user deployment.

## Development

~~~bash
pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q app.py litreview tests
pytest -q
ruff check .
~~~

CI runs compilation, tests, and lint for Python 3.11, 3.12, and 3.13 on pushes and pull requests to main. See docs/DEVELOPMENT.md and CONTRIBUTING.md.

## Roadmap

- [x] Multi-provider metadata discovery
- [x] DOI/title deduplication and per-run relevance ranking
- [x] Evidence quote verification for imported PDFs
- [x] XLSX / CSV / BibTeX exports
- [x] Initial AVYRA brand system and repository foundation
- [ ] Query expansion and documented search strategies
- [ ] Backward and forward citation discovery
- [ ] Better study-design and bias assessment with evidence traceability
- [ ] Research synthesis matrix and gap exploration
- [ ] OCR for scanned PDFs
- [ ] Search recall and ranking evaluation benchmark

## License

No open-source license has been selected yet. Until a license is added, reuse and redistribution are not granted by default.
