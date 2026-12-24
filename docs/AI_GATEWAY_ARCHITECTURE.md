# AVYRA AI Gateway Architecture

## Objective

The AI Gateway is the only application boundary for model inference. Research agents must not call OpenAI, Anthropic, Gemini, or Ollama directly. They submit provider-neutral requests to the gateway and receive normalized responses.

The first deployment is local and single-user. The data model already has an owner boundary, currently fixed to `local`. Cloud deployment must derive owner IDs from an authenticated principal before multi-user use.

## Credential modes

### Operator-managed

The operator configures backend-only environment variables: `AVYRA_OPENAI_API_KEY`, `AVYRA_ANTHROPIC_API_KEY`, and `AVYRA_GEMINI_API_KEY`. These keys are not copied into SQLite.

### BYOK

A user supplies a provider key once. The backend encrypts it with AES-256-GCM using `AVYRA_CREDENTIALS_MASTER_KEY`. Only ciphertext and key-version metadata are stored. API responses, logs, model records, and usage events must never contain plaintext keys.

Generate a 256-bit URL-safe key:

~~~bash
python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
~~~

Keep the master key outside Git and the database, and back it up safely. Losing it makes BYOK ciphertext unreadable. Rotation requires a planned decrypt/re-encrypt migration.

### Local Ollama

The MVP accepts only loopback URLs (`localhost`, `127.0.0.1`, or `::1`) to avoid making the local API an arbitrary network proxy. Local Ollama does not require an API key.

## Provider adapters

| Provider | Integration | Discovery |
|---|---|---|
| OpenAI | Responses API | `GET /v1/models` |
| Anthropic | Messages API | `GET /v1/models` |
| Google Gemini | Interactions API with `store=false` (Python SDK `>=2.0,<3.0`) | Gemini model listing |
| Ollama | Native `/api/chat` | `/api/tags` |

The first adapter release supports model discovery and non-streaming text generation. Streaming, cancellation, images/PDF multimodality, tool execution, and provider-specific structured output are later capabilities. The registry marks capabilities conservatively.

Gemini calls explicitly set `store=false`; AVYRA's local database remains the conversation source of truth.

## Routing semantics

- Simple mode uses the user's global default connection/model.
- Advanced mode may pin an agent to a connection/model.
- Agent assignment `inherit` uses the global default.
- A manual request can explicitly override selection.
- Auto currently resolves the configured default; autonomous ranking is not implemented yet.
- Local Only rejects cloud connections.
- No automatic fallback is performed.
- Cloud generation requires a global cloud opt-in and per-request confirmation while `ask_before_cloud` is enabled.

The selected model is used exactly or the operation fails clearly; the gateway never silently substitutes another model/provider.

## Data model

- `ai_provider_connections`: provider, credential source, local base URL, encrypted BYOK ciphertext.
- `ai_model_catalog`: discovered model IDs and conservative capabilities.
- `ai_preferences`: mode, performance preference, default model, privacy controls, budget preferences.
- `ai_agent_assignments`: optional per-agent pinned model.
- `ai_usage_events`: model/source, token counts, latency, optional estimated cost, request ID.

Pricing is not inferred. Estimated cost stays null until a trusted pricing snapshot exists. Provider billing pages remain authoritative.

## API surface

Base path: `/api/v1/ai`

- GET /providers
- GET /connections
- POST /connections
- POST /connections/{id}/test
- DELETE /connections/{id}
- GET /models
- GET /preferences
- PATCH /preferences
- GET /assignments
- PUT /assignments/{agent_key}
- GET /usage
- GET /ollama/status
- GET /ollama/models
- POST /generate

Swagger documentation: `/docs`.

## Cloud migration requirements

1. Add authentication and derive owner ID from the authenticated principal, never a client field.
2. Migrate SQLite to PostgreSQL and test owner isolation for every query.
3. Move encryption to KMS/envelope encryption and operator secrets to a secret manager.
4. Enforce HTTPS, rate limits, request-size limits, actual budget enforcement, and audit controls.
5. Build AVYRA Local Bridge with authenticated outbound connectivity for cloud users wanting laptop Ollama.
6. Add streaming, cancellation, structured outputs, tools, capability checks, and provider-specific retries.
7. Add curated model capabilities and versioned pricing; never infer these from model names.

This MVP is local-first, not a public multi-user SaaS service.


## Gemini SDK compatibility

The Python dependency is constrained to `google-genai>=2.0,<3.0`. SDK 1.x is not compatible with the current Interactions API steps schema. SDK 3.x is excluded until its major-version migration is reviewed and tested.
