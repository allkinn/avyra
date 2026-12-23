# Security and privacy

AVYRA is designed for local single-user operation. Users are responsible for the confidentiality and licensing status of imported documents.

## Secrets

- Store API keys in .env or local Streamlit secrets.
- Never put API keys in source code, screenshots, issues, commits, or exported notebooks.
- .env, .streamlit/secrets.toml, private keys, and local databases are excluded by .gitignore.
- If a secret is committed, revoke or rotate it immediately. Removing it in a later commit does not remove it from Git history.

## Document processing

- PDF, DOCX, and TXT extraction runs locally.
- The proposal is sent to the configured LLM only when the user enables LLM-assisted profiling and submits the analysis action.
- Paper PDF text is sent to the configured LLM only when the user explicitly runs full-text AI analysis.
- Review the provider's data-retention, training, and processing terms before submitting confidential or unpublished research.
- Do not upload copyrighted or subscription-only PDFs to public repositories or third-party services unless the applicable license or institutional agreement permits it.

## Local storage

SQLite data is stored under data/. Imported PDFs are stored under data/pdfs/. Back up these directories separately if needed; they are intentionally not part of the repository.

## Reporting a vulnerability

Do not post API keys, private PDFs, or exploit details in a public issue. Contact the repository maintainer privately through GitHub security reporting when available.
