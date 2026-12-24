<div align="center">
  <img src="assets/avyra-wordmark.svg" alt="AVYRA — Autonomous Research Intelligence" width="520" />
  <h3>From confusion to a defensible research proposal.</h3>
  <p>Your AI Research Supervisor — a guided research journey for university students.</p>
</div>

> AVYRA starts with a conversation, not a document upload. Students can arrive without a research idea, title, or proposal.

## Student journey
1. **Discovery chat:** learn interests, skills, experience, method preferences, lab/equipment access, budget, timeline, and constraints.
2. **Research exploration:** search literature and recommend feasible topic directions with traceable evidence.
3. **Supervisor approval loop:** prepare a concept note, record real supervisor feedback, revise, resubmit, and repeat until approval is explicitly reported.
4. **Proposal generation:** after topic approval, generate Bab I–III using relevant literature, methodology checks, and the verified local template.
5. **Proposal review:** check academic consistency, methods, ethics/safety, and citations; continue revisions with supervisor feedback.

The current approved Sarjana Fisika proposal template and proposal-stage rubric are still unverified. AVYRA must not claim a generic structure is official Unhas format.

## Local stack
| Component | Technology | URL |
|---|---|---|
| Frontend | React + TypeScript + Vite | http://127.0.0.1:5173 |
| Backend | FastAPI | http://127.0.0.1:8000 |
| API docs | Swagger / OpenAPI | http://127.0.0.1:8000/docs |
| Database | SQLite | data/avyra.db |

Legacy Streamlit and data/litreview.db remain during migration.

## Implemented workflow foundation
- First visit shows a conversation-first welcome screen; no upload required.
- Guided prompts collect interests, skills, methods, facilities, budget, timeline, and constraints.
- Discovery messages and student context persist per project.
- Clarifications stay in chat without advancing the profile. In offline mode, use `catat: <answer>` to confirm a relevant term the rules missed. Use **Ubah** to reopen a field before supervisor submission.
- Create named projects and use the sidebar menu to rename or permanently delete one. Deletion removes its chat, profile, and reviews. Usage accounting is retained without the project ID.
- Students can submit a topic brief to a supervisor, or request an AI check of its clarity. Basic checks reject empty and obvious test input. They do not verify research quality or actual supervisor approval.
- A submitted or approved topic can be reopened for revision. Earlier approval no longer unlocks progress, while existing reviews and proposal drafts are retained for comparison.
- Supervisor feedback rounds are numbered and persisted.
- Requested revisions can be marked resubmitted, and further rounds can continue.
- Proposal Studio is locked until topic approval is explicitly reported by the student. It supports Crossref literature search, selecting sources, AI-generated editable chapters, AI review, saving, and DOCX export.

Discovery uses offline guidance by default. Enable **Gunakan model AI** to route a turn through the Discovery agent in AI Settings. The model receives the current message, excerpts from up to five recent messages, and the project profile. Cloud permission and confirmation follow AI Settings. Topic ranking and automatic feedback rewriting remain future stages. Proposal generation and review need a configured model in AI Settings. Crossref search sends the entered keywords to Crossref. The model receives the topic, student profile, selected source metadata and available abstracts, and supervisor feedback. Cloud processing follows the configured AI permissions and confirmation settings. Review receives the saved draft and selected source metadata and abstracts. Crossref metadata and abstracts do not replace checking full articles, and the proposal template is not yet verified.

## Run locally
Requirements: Python 3.11+ and Node.js 20+.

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

AVYRA includes a local AI Gateway for OpenAI, Anthropic, Google Gemini, and Ollama.

- **Managed keys:** operator configures provider keys in the backend root `.env`.
- **BYOK:** add a personal provider key in **AI Settings**. The backend encrypts it with AES-256-GCM.
- **Ollama:** connect a model served at a loopback URL such as `http://127.0.0.1:11434`.
- **Simple Mode:** choose one default connection and model.
- **Advanced Mode:** pin a separate connection/model for each research agent.
- **Privacy:** cloud use is disabled by default. Enable cloud processing in AI Settings and confirm each cloud transfer while confirmation is enabled.

### First-time AI setup

~~~bash
cp .env.example .env
python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
~~~

Copy the printed value into `AVYRA_CREDENTIALS_MASTER_KEY` in the root `.env`. Keep the value backed up securely; saved BYOK keys cannot be decrypted if the master key is lost. Add optional operator-managed provider keys to the same file. Restart AVYRA after changing backend environment variables.

Open **AI Settings** from the left sidebar to add a BYOK or managed connection, connect Ollama, test the connection, and discover available models.

**Important MVP boundaries:** this release is local and single-user, without account authentication. BYOK credentials belong to the local installation, not separate student accounts. The generation endpoint is non-streaming text; streaming, tool execution, multimodal PDF/image input, autonomous benchmark-based model routing, pricing snapshots, and hard budget enforcement are later work. Never deploy this local API publicly as a multi-user service before authentication, tenant isolation, and cloud secret management are implemented.

## Academic references
- [Unhas final-project guide](docs/UNHAS_PEDOMAN_TUGAS_AKHIR_2023.md)
- [Anonymized student proposal analysis](docs/PROPOSAL_SAMPLE_ANALYSIS_FISIKA_UNHAS.md)
- [Physics instrumentation pilot profile](docs/PILOT_PROFILE_FISIKA_ELEKTRONIKA_INSTRUMENTASI.md)
- [Agent workflow](docs/AGENT_WORKFLOW.md)
- [Product vision](docs/PRODUCT_VISION.md)

Project data remains local by default. Provider credentials stay in the backend environment, never browser variables. The first release is single-user local development without authentication. Uploads are optional for later stages, never an entry requirement.
