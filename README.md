<div align="center">
  <img src="assets/avyra-wordmark.svg" alt="Avyra — Autonomous Research Intelligence" width="520" />
  <h3>From confusion to a defensible research proposal.</h3>
  <p>Your AI Research Supervisor — a guided research journey for university students.</p>
</div>

> Students can start with Discovery, literature, discussion, or an editable proposal, with or without a research idea.

## Student journey
1. **Choose a starting point:** use Discovery without a topic, or open literature, discussion, or proposal directly.
2. **Research exploration:** search literature without AI or use **Diskusi TA** for AI-assisted coaching. Discovery remains available throughout.
3. **Supervisor approval loop:** prepare a concept note, record real supervisor feedback, revise, resubmit, and repeat until approval is explicitly reported.
4. **Proposal generation:** prepare Bab I–III for consultation when a topic or approved discussion and sources are available.
5. **Proposal review:** check academic consistency, methods, ethics/safety, and citations; continue revisions with supervisor feedback.

The current approved Sarjana Fisika proposal template and proposal-stage rubric are still unverified. Avyra must not claim a generic structure is official Unhas format.

## Local stack
| Component | Technology | URL |
|---|---|---|
| Frontend | React + TypeScript + Vite | http://127.0.0.1:5173 |
| Backend | FastAPI | http://127.0.0.1:8000 |
| API docs | Swagger / OpenAPI | http://127.0.0.1:8000/docs |
| Database | SQLite | data/avyra.db |

Legacy Streamlit and data/litreview.db remain during migration.

## Implemented workflow foundation
- First visit lets students choose a starting point; no upload required.
- Guided prompts collect interests, skills, methods, facilities, budget, timeline, and constraints.
- Discovery messages and student context persist per project.
- Clarifications stay in chat without advancing the profile. In offline mode, use `catat: <answer>` to confirm a relevant term the rules missed. Use **Ubah** to reopen a field before supervisor submission.
- Create named projects and use the sidebar menu to rename or permanently delete one. Deletion removes its chat, profile, and reviews. Usage accounting is retained without the project ID.
- Students can submit a topic brief to a supervisor, or request an AI check of its clarity. Basic checks reject empty and obvious test input. They do not verify research quality or actual supervisor approval.
- A submitted or approved topic can be reopened for revision. Earlier approval no longer unlocks progress, while existing reviews and proposal drafts are retained for comparison.
- Supervisor feedback rounds are numbered and persisted.
- Requested revisions can be marked resubmitted, and further rounds can continue.
- Proposal Studio can open before Discovery. Topic and proposal decisions are recorded separately. It supports Crossref literature search, selecting sources, AI-generated editable chapters, AI review, saving, and DOCX export.

Discovery can propose the research interest from an approved discussion or selected article titles. With a configured AI model, the user can request additional profile suggestions drawn only from exact quotations in their last five discussion messages. Each suggestion requires explicit approval and never overwrites an existing answer. The model does not receive journal metadata as evidence of personal skills or resources, though its categorization can still be wrong. Cloud transfer follows the usual confirmation settings. Only excerpts of messages are analyzed, not attached full documents.

Discovery uses offline guidance by default. Enable **Gunakan model AI** to route a turn through the Discovery agent in AI Settings. The model receives the current message, excerpts from up to five recent messages, and the project profile. Cloud permission and confirmation follow AI Settings. Topic ranking and automatic feedback rewriting remain future stages. Proposal generation and review need a configured model in AI Settings. Crossref search sends the entered keywords to Crossref. The model receives the topic, student profile, selected source metadata and available abstracts, and supervisor feedback. Cloud processing follows the configured AI permissions and confirmation settings. Review receives the saved draft and selected source metadata and abstracts. Crossref metadata and abstracts do not replace checking full articles, and the proposal template is not yet verified.

## Run locally
Requirements: Python 3.11+ and Node.js 20+.

The optional legacy Streamlit app and spreadsheet exporters require `pip install -e ".[legacy]"`. The development setup includes these dependencies.

~~~bash
git pull origin main
./dev.sh
~~~

Windows PowerShell:
~~~powershell
git pull origin main
.\dev.ps1
~~~

Open http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs.

## AI Gateway

Avyra includes a local AI Gateway for ChatGPT plan connections, OpenAI, Anthropic Claude, Google Gemini, DeepSeek, and Ollama.

- **ChatGPT plan:** local installations can authorize an eligible ChatGPT account through the official Sign in with ChatGPT flow.
- **Claude, Gemini, and DeepSeek:** use the provider API key (API billing or quota applies). Consumer chat subscriptions do not automatically include API access. Avyra does not sign in to these consumer accounts.
- **Managed keys:** operator configures provider keys in the backend root `.env`.
- **BYOK:** add a personal provider key in **AI Settings**. The backend encrypts it with AES-256-GCM.
- **Ollama:** connect a model served at a loopback URL such as `http://127.0.0.1:11434`.
- **Simple Mode:** choose one default connection and model.
- **Advanced Mode:** pin a separate connection/model for each research agent.
- **Privacy:** cloud use is disabled by default. Enable cloud processing in AI Settings and confirm each cloud transfer while confirmation is enabled.

### Use a ChatGPT plan in the local app

Open **AI Settings**, choose **Continue with ChatGPT**, and complete sign-in and plan-usage permission in the browser. Avyra tests the connection and loads the account’s available models. Choose the ChatGPT connection and model under **Default connection** and **Default model**, save them, and enable cloud processing. Individual cloud requests still require confirmation when that setting is enabled. The ChatGPT plan has its own account eligibility and usage limits. A successful sign-in does not guarantee access to any particular model. Manage usage in ChatGPT settings.

The ChatGPT flow is limited to the local single-user runtime and does not require an API key or `AVYRA_CREDENTIALS_MASTER_KEY`. It stores OAuth tokens in `data/chatgpt-credentials/` (or the configured `AVYRA_DATA_DIR`), with owner-only directory and file permissions on Unix. These files contain sensitive credentials and are not encrypted by the BYOK master key. Do not share or commit them. Signing out attempts to revoke the refresh token, clears the local tokens, and removes this connection from default and pinned model selections. Avyra reports if remote revocation cannot be confirmed. Reconnecting a saved account retains its registration and verifies that the identity matches.

ChatGPT plan requests use the official Responses API streaming contract with `store=false`. The plan preview does not support `max_output_tokens` or temperature, so those per-request settings are not applied to ChatGPT plan connections. Avyra collects the stream before returning a response to its UI. The separate OpenAI API-key connection continues to use API billing. Commercial or remotely hosted versions require separate eligibility and security review.

### First-time API-key setup

~~~bash
cp .env.example .env
python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
~~~

Keep personal configuration and keys in the root `.env`, not the tracked `.env.example`. The example is a template that may change when Avyra is updated. If `.env` already exists, edit it directly instead of copying over it.

Copy the printed value into `AVYRA_CREDENTIALS_MASTER_KEY` in the root `.env`. Keep the value backed up securely; saved BYOK keys cannot be decrypted if the master key is lost. Add optional operator-managed provider keys to the same file. Restart Avyra after changing backend environment variables.

Open **AI Settings** from the left sidebar to add a BYOK or managed connection, connect Ollama, test the connection, and discover available models.

**Important MVP boundaries:** this release is local and single-user, without account authentication. BYOK credentials belong to the local installation, not separate student accounts. The UI generation endpoint returns completed text; live output streaming, tool execution, multimodal PDF/image input, autonomous benchmark-based model routing, pricing snapshots, and hard budget enforcement are later work. Never deploy this local API publicly as a multi-user service before authentication, tenant isolation, and cloud secret management are implemented.

## Academic references

### Literature research before supervision

**Diskusi TA** uses the Topic Research Agent from AI Settings. Start from scratch or bring an idea. Preview editable text from a PDF with selectable text, DOCX or TXT (5 MB per file). Sending a message saves the submitted text with the conversation in the project database. The selected model receives the Discovery profile, rolling notes and recent exchanges including document text. For long attachments and supervisor feedback, Avyra fits selected excerpts into the 40,000-character JSON input budget. It ranks passages locally using the current question or revision terms and retains the full submitted text in project history. Follow-up questions can retrieve different passages from the latest attachment. The extraction safety limit is 8,388,608 characters. Cloud permissions follow AI Settings. The student must explicitly approve the proposed direction. Continuing the conversation deactivates the previous direction while preserving its history. Run the existing startup script or apply Alembic migration 0005 before use.

An approved summary supplies editable search terms. Searching with automatic selection enabled picks up to ten matching results using year, open access and publisher filters. Explicit selections and exclusions survive searches. Check extra articles manually up to the 100-record workspace capacity. The first draft action uses the approved direction and selected sources, with abstracts shortened to fit model input. It never replaces an existing saved draft.

The literature tab searches Crossref, OpenAlex, Semantic Scholar, and Europe PMC and ranks saved articles by exact keyword overlap in titles and available abstracts; this is not an AI or semantic relevance score. An optional PDF with a text layer, DOCX, or TXT (up to 5 MB) can be processed locally to suggest search terms; review them before searching. Only the submitted query is sent to metadata providers. The keyword extractor in the literature tab does not retain uploaded files or text. Selected DOI records are shared with Proposal Studio and can be revisited during supervisor revisions. Open-access status comes from source metadata and may be unknown; journal quartile remains unknown until a properly licensed, dated and field-specific source is available.

The optional year filter is sent to the search providers and filters the displayed saved sources without deleting them. Records with unknown years are hidden while filtering. Selected references can be downloaded as RIS for reference managers, individually or in a batch; available metadata should be checked for completeness.

Optional ScienceDirect search and on-demand PDF retrieval require `ELSEVIER_API_KEY` in backend `.env` and, where applicable, `ELSEVIER_INST_TOKEN`. API credentials alone do not grant access; verify API, institutional and individual article entitlements with Elsevier. The optional backend PDF endpoint makes a request to the official Elsevier article API only when called, does not follow redirects, and reports denied, unavailable or non-PDF responses. A valid returned PDF does not prove that it contains the complete article; check the file. The current implementation uses backend-configured credentials and does not sign students in to their ScienceDirect accounts. Open-access links may open a publisher or repository page instead of a direct PDF. Some sources can fail or require provider credentials; partial search results and warnings are displayed. The existing approval and proposal workflow remains compatible with older projects.
- [Unhas final-project guide](docs/UNHAS_PEDOMAN_TUGAS_AKHIR_2023.md)
- [Anonymized student proposal analysis](docs/PROPOSAL_SAMPLE_ANALYSIS_FISIKA_UNHAS.md)
- [Physics instrumentation pilot profile](docs/PILOT_PROFILE_FISIKA_ELEKTRONIKA_INSTRUMENTASI.md)
- [Agent workflow](docs/AGENT_WORKFLOW.md)
- [Product vision](docs/PRODUCT_VISION.md)

Project data remains local by default. Cloud processing sends approved request content to the chosen provider. BYOK credentials are stored encrypted by the backend, while ChatGPT plan credentials are kept in owner-only local files, never browser variables. The first release is single-user local development without authentication. Uploads are optional for later stages, never an entry requirement.

### Experimental multi-user mode

The application can be run in an experimental multi-user mode for local evaluation. It is not ready for public deployment without an independent security review, shared rate limiting, account recovery and email verification, a production HTTPS deployment, and a backup and migration plan. In particular, the application-level login limit is per process and cannot protect a multi-worker deployment by itself.

Set `AVYRA_MULTIUSER=true` for the backend and `VITE_AVYRA_MULTIUSER=true` for the frontend. Set `AVYRA_CORS_ORIGINS` to the exact frontend origin. Cookies use `Secure` by default. For localhost HTTP testing only, set `AVYRA_COOKIE_SECURE=false` on the backend. Set `VITE_API_BASE_URL` to the browser-reachable API URL. Apply Alembic migrations before starting. Existing projects remain unowned and are not automatically shown to a new account.

To preview assigning all unowned local projects to an existing account on a trusted, backed-up database, run `python -m scripts.claim_local_projects --account-email USER_EMAIL`. Add `--apply` to perform the assignment after reviewing the list. Existing local AI connections and credentials are not migrated. Configure the account's own provider connection. Managed provider keys, server-local Ollama and ChatGPT account sign-in are unavailable in multi-user mode. Citation download history is stored separately for each account in the current browser, and records download attempts rather than confirming successful downloads.


### Invite-only closed beta (experimental)

This mode is intended for a small, supervised pilot, not general public hosting. Do not enable it on the production database before reviewing security and testing backup/restore. Existing local and normal multi-user modes remain unchanged when the flag is off.

1. Use a clean, backed-up database and apply the Alembic migrations. Set `AVYRA_MULTIUSER=true`, `VITE_AVYRA_MULTIUSER=true`, and `AVYRA_CLOSED_BETA=true`. Use HTTPS, exact CORS origins, secure cookies, a private or access-controlled deployment, and reverse-proxy rate limits.
2. Generate a unique random invitation for each participant, for example:

   ~~~bash
   python -c 'import secrets,hashlib; s=secrets.token_urlsafe(24); print(s); print(hashlib.sha256(s.encode()).hexdigest())'
   ~~~

   Privately provide the first line to the intended participant only. Add their normalized email and the second line (SHA-256 hex digest) to the server-only `AVYRA_BETA_INVITES` JSON object. At most five addresses are accepted; malformed configuration denies registration. Do not commit the hashes or actual codes. Registration requires the matched email and code, and the unique account email prevents multiple registrations. Existing accounts on a reused database do not re-register: use a clean database. Removing an email from the list and restarting the application revokes access to its existing sessions.
3. Start without sponsor credentials for zero operator AI spend. BYOK remains available. Optionally set a **separate** server-only `AVYRA_BETA_API_KEY` and `AVYRA_BETA_GEMINI_MODEL` to an eligible Gemini model (no default paid model is set). The participant may enable cloud processing and confirm each transfer in AI Settings. The fixed sponsor model is automatically used when no personal default or pinned model is configured. A personal BYOK connection remains usable with its own billing. The sponsor key is never sent to the frontend or stored in the database. Verify provider terms and model suitability on non-confidential samples before permitting participant documents. Do not use a shared ChatGPT subscription.
4. The backend reserves an attempted sponsored inference before the provider call, using atomic SQL upserts and updates in SQLite or PostgreSQL. Defaults: 5 attempts per account per UTC day, 100 attempts total across the beta, 60,000 input content bytes, and 6,000 maximum output tokens per call. A failed attempt still consumes quota, because billing may already have occurred; retrying cannot bypass the counter. All caps can be reduced in server configuration, and the global total does not reset across app restarts. The caps are request/size controls, **not exact monetary spending guarantees**. Set a separate provider project budget/hard cap when supported, monitor actual billing, and stop sponsor access by clearing its key or setting total cap to zero. AI settings displays remaining attempts. Non-AI routes remain available after the AI quota is exhausted.
5. At the end of the pilot, remove the invite list (or take the beta offline) and remove the sponsor key. Export/retain only data that participants agreed to keep, back up securely, and remove data per the pilot's retention policy.

Before inviting anyone, test login/revocation, account separation, sponsor opt-in, persistent counters, and non-AI functions when the sponsor quota is exhausted. The beta does not remove the existing experimental multi-user security and deployment limitations; do not expose it to the open internet without independent review. Do not promise unlimited AI or verified novelty.
