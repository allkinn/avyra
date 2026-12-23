# Development guide

## Environment

Use Python 3.11 or later and create an isolated virtual environment.

~~~bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
~~~

## Run the app

~~~bash
streamlit run app.py
~~~

Or run ./start.sh for the default local setup.

## Checks

~~~bash
python -m compileall -q app.py litreview tests
pytest -q
ruff check .
~~~

## Code organization

- Keep UI presentation in app.py unless it becomes large enough to justify a dedicated UI package.
- Keep provider-specific API parsing in litreview/sources.py until providers need independent lifecycle/authentication logic.
- Keep scoring calculations deterministic and testable outside Streamlit.
- Avoid sending user documents to cloud services without an explicit UI action.
- Do not log raw request URLs or request headers because they may contain API credentials.
- Add regression tests for import/export bugs and database migrations.

## Adding a scholarly provider

1. Implement an adapter returning the common paper record fields.
2. Preserve provider name and source identifier.
3. Normalize DOI values and publication dates.
4. Apply rate limits and finite timeouts.
5. Sanitize errors; never include request headers or API keys.
6. Add mocked tests for response parsing and failure behavior.

## Database compatibility

The database filename remains data/litreview.db for continuity with the initial MVP. Schema changes should use idempotent migrations in init_db(). Never reset or delete a user's database during normal startup.
