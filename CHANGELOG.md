# Changelog

All notable changes to AVYRA are documented here.

## Unreleased — Local web application foundation

- Added a FastAPI REST backend with health, academic-profile, and research-project endpoints.
- Added a SQLAlchemy project model and Alembic migration for the new application database.
- Kept the legacy literature database separate to avoid destructive migration.
- Added a React, TypeScript, and Vite frontend connected to the local API.
- Added local development scripts for Linux/macOS and Windows PowerShell.
- Added API and local-development documentation.
- Extended CI to validate the backend, migrations, tests, lint, and frontend production build.

## 0.1.0 — Initial public foundation

- Rebranded the literature review MVP as AVYRA.
- Added the Midnight Intelligence Streamlit theme and SVG brand assets.
- Retained OpenAlex, Crossref, and Semantic Scholar metadata discovery.
- Retained relevance ranking, paper library, full-text import, and export workflows.
- Added XLSX illegal-control-character sanitization.
- Hardened provider errors to avoid leaking credential-bearing request URLs.
- Enabled SQLite foreign-key enforcement, WAL mode, and a connection busy timeout.
- Added architecture, data source, scoring, security, and development documentation.
- Added repository hygiene, development dependencies, and GitHub Actions CI.
