# AVYRA REST API Contract — v1

Base URL: http://127.0.0.1:8000/api/v1

The API is intended for the local React frontend. JSON request and response bodies use UTF-8. Dates are ISO 8601 strings. The initial development API is local-only and has no user authentication.

## System

### GET /health

Returns service and database readiness.

Example response:

~~~json
{
  "status": "ok",
  "service": "avyra-api",
  "version": "0.2.0",
  "database": "connected"
}
~~~

## Academic profiles

### GET /academic-profiles

Returns summary records for profiles available in the configured profiles directory.

### GET /academic-profiles/{profile_id}

Returns the complete JSON profile, including provenance, discipline criteria, institution mapping, and open questions. A 404 is returned if the ID is unknown.

The Fisika Elektronika dan Instrumentasi profile is a draft baseline for Program Studi Sarjana Fisika, FMIPA, Universitas Hasanuddin. Its proposal template status remains pending; the frontend must not present it as an officially approved department profile.

## Research projects

### POST /projects

Creates a local research project.

Request:

~~~json
{
  "title": "Karakterisasi sensor suhu",
  "academic_profile_id": "fisika-elektronika-instrumentasi",
  "student_context": {
    "interest": "sensor dan instrumentasi"
  }
}
~~~

All fields are optional; defaults are a project named Riset Baru, the pilot academic profile, and an empty context. The new project starts at stage discovery with active status.

Returns 201 and the saved project record.

### GET /projects

Lists projects ordered by most recently updated. Supports limit (1–100) and offset (0 or greater).

### GET /projects/{project_id}

Returns the saved project or 404.

### PATCH /projects/{project_id}

Updates title, description, or student_context. Workflow stage and status are not directly mutable through this general patch endpoint; they will be controlled by workflow commands in a later implementation phase.

## Error shape

FastAPI validation errors use its standard 422 response. Application errors use the FastAPI detail field.

## Compatibility and versioning

- All routes are under /api/v1.
- Additive response fields should be preferred.
- Breaking changes require a new API version or a documented compatibility window.
- API schemas are validated by Pydantic.
- The OpenAPI schema served by /openapi.json is the executable contract.
