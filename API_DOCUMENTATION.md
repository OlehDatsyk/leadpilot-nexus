# LeadPilot Nexus - API Documentation

Base URL (local): `http://localhost:8000`
Base URL (Render): `https://<your-app>.onrender.com`

Interactive, always-up-to-date docs are also available at runtime:

- Swagger UI: `/docs`
- ReDoc: `/redoc`

All request/response bodies are JSON unless noted otherwise. No endpoint requires
authentication (this is a single-user portfolio deployment - see `ARCHITECTURE.md` and the
README's Future Improvements for adding auth). No endpoint ever returns an AI provider API key.

---

## System

### `GET /api/health`

Health check used by the launcher scripts and suitable for Render's health check path.

**Response `200`**
```json
{ "status": "healthy", "application": "LeadPilot Nexus" }
```

---

## Leads

### `GET /api/leads`

List leads with search, filtering, sorting and pagination.

**Query parameters** (all optional)

| Param            | Type   | Default      | Notes                                             |
|-------------------|--------|--------------|-----------------------------------------------------|
| `search`          | string | `""`         | Matches name, email, company, job title, or tags   |
| `status`          | string | `""`         | Exact match, e.g. `New`, `Qualified`               |
| `priority`        | string | `""`         | `Low` / `Medium` / `High`                          |
| `classification`  | string | `""`         | `Cold` / `Warm` / `Hot`                            |
| `source`          | string | `""`         | Exact match                                         |
| `sort_by`         | string | `created_at` | Any Lead column name                                |
| `sort_dir`        | string | `desc`       | `asc` or `desc`                                     |
| `page`            | int    | `1`          |                                                       |
| `page_size`       | int    | `25`         | Max `200`                                           |

**Response `200`**
```json
{
  "items": [ { "id": 1, "first_name": "Jane", "last_name": "Doe", "...": "..." } ],
  "total": 1,
  "page": 1,
  "page_size": 25
}
```

### `POST /api/leads`

Create a lead. Also fires any enabled workflow whose `trigger_type` is `lead_created`.

**Request body**
```json
{
  "first_name": "Jane",
  "last_name": "Doe",
  "email": "jane.doe@example.com",
  "phone": "555-1234",
  "job_title": "VP of Sales",
  "company": "Acme Corp",
  "industry": "Software",
  "company_size": "51-200",
  "location": "Austin, TX",
  "website": "https://acme.example.com",
  "source": "Website",
  "status": "New",
  "priority": "Medium",
  "tags": "priority,demo",
  "notes": "Met at a trade show."
}
```
Only `first_name` is required; every other field defaults to an empty string / `"New"` /
`"Medium"`.

**Response `200`** - the created lead, same shape as an item in `GET /api/leads`.
**Response `422`** - validation error (e.g. missing `first_name`, or an `email` without `@`).

### `GET /api/leads/{id}`

**Response `200`** - the lead. **`404`** if not found.

### `PUT /api/leads/{id}`

Partial update - send only the fields you want to change.

**Request body (example)**
```json
{ "status": "Contacted", "priority": "High" }
```

**Response `200`** - the updated lead. **`404`** if not found.

### `DELETE /api/leads/{id}`

Deletes the lead and cascades to its interactions, AI analyses, tasks, and workflow runs.

**Response `200`**: `{ "success": true }`. **`404`** if not found.

### `POST /api/leads/import`

Multipart CSV upload. Field name must be `file`.

Expected columns (header row): `first_name, last_name, email, phone, job_title, company,
industry, company_size, location, website, source, notes`. `first_name` is required per row;
any other missing columns default to empty. Bad rows are skipped and reported, never crash the
import. Capped at 2000 rows per upload.

```bash
curl -X POST http://localhost:8000/api/leads/import -F "file=@data/sample_leads.csv"
```

**Response `200`**
```json
{ "imported": 10, "skipped": 0, "errors": [] }
```

**Response `400`** - file is not a `.csv`, or has no readable header row.

### `GET /api/leads/export`

Streams a CSV download of every lead (`Content-Disposition: attachment`).

```bash
curl -O -J http://localhost:8000/api/leads/export
```

### `GET /api/leads/{id}/interactions`
`GET /api/leads/{id}/tasks`
`GET /api/leads/{id}/analyses`
`GET /api/leads/{id}/workflow-runs`

Convenience endpoints returning everything of that type scoped to one lead. Each `404`s if the
lead doesn't exist.

---

## AI

Every AI endpoint below shares the same request/response shape.

**Request body - `AIRequest`**

| Field               | Type   | Default          | Notes                                                          |
|----------------------|--------|------------------|--------------------------------------------------------------------|
| `provider`           | string | `"auto"`         | `auto` \| `openai` \| `anthropic` \| `gemini` \| `groq`            |
| `tone`                | string | `"Professional"` | `Professional` \| `Friendly` \| `Concise` \| `Persuasive` (outreach/follow-up only) |
| `length`              | string | `"Medium"`       | `Short` \| `Medium` \| `Long` (outreach/follow-up only)            |
| `channel`             | string | `"Email"`        | `Email` \| `LinkedIn message` \| `Short follow-up` \| `Sales introduction` \| `Product pitch` (outreach only) |
| `previous_message`    | string | `""`             | Optional context for follow-up generation                          |
| `previous_response`   | string | `""`             | Optional context for follow-up generation                          |

**Response - `AIResultOut`**

```json
{
  "success": true,
  "provider_used": "anthropic",
  "analysis_type": "full_analysis",
  "result": { "summary": "...", "pain_points": ["..."], "...": "..." },
  "attempts": [
    { "provider": "openai", "status": "failed", "reason": "OpenAI request failed: ..." },
    { "provider": "anthropic", "status": "success" }
  ],
  "error": null
}
```

On total failure (nothing configured, or every configured provider failed):

```json
{
  "success": false,
  "provider_used": null,
  "analysis_type": "full_analysis",
  "result": {},
  "attempts": [
    { "provider": "openai", "status": "skipped", "reason": "not configured" }
  ],
  "error": "AI provider is not configured. Add at least one AI API key in .env."
}
```

Note: this endpoint always returns HTTP `200` even when the AI call failed - `success: false` +
`error` is how failure is communicated, since "no provider available" is an expected, handled
outcome, not a server error.

### `GET /api/ai/providers`

Reports configuration status only - never returns key values.

**Response `200`**
```json
{
  "providers": [
    { "name": "openai", "display_name": "OpenAI", "configured": true, "model": "gpt-4o-mini" },
    { "name": "anthropic", "display_name": "Anthropic Claude", "configured": false, "model": "claude-3-5-sonnet-20241022" },
    { "name": "gemini", "display_name": "Google Gemini", "configured": false, "model": "gemini-1.5-flash" },
    { "name": "groq", "display_name": "Groq", "configured": false, "model": "llama-3.3-70b-versatile" }
  ],
  "priority_order": ["openai", "anthropic", "gemini", "groq"],
  "primary": "openai"
}
```

### `POST /api/leads/{id}/analyse` (alias: `/analyze`)

Full lead analysis. `result` shape: `summary`, `customer_profile`, `pain_points[]`,
`buying_signals[]`, `risk_factors[]`, `recommended_approach`, `recommended_next_action`.

### `POST /api/leads/{id}/score`

AI lead scoring. On success, also updates the lead's `score` and `classification` columns.
`result` shape: `score` (0-100), `classification` (`Cold`/`Warm`/`Hot`), `reasoning`,
`recommended_action`.

### `POST /api/leads/{id}/outreach`

Personalized outreach generation. `result` shape: `subject` (may be empty), `message`.

### `POST /api/leads/{id}/followup`

Follow-up message generation, factoring in days since last contact and (if available) the
previous outreach message. Same `result` shape as `/outreach`.

### `POST /api/leads/{id}/summary`

Lead history summary. `result` shape: `summary`, `key_points[]`.

### `POST /api/leads/{id}/next-action`

Recommends one of: `Contact now`, `Send email`, `Follow up later`, `Research company`,
`Change priority`, `Mark as qualified`, `Mark as inactive`, `Schedule follow-up`. `result`
shape: `action`, `reasoning`.

### `POST /api/leads/{id}/classify`

Classifies pipeline stage. On success, also updates the lead's `status`. `result` shape:
`stage` (one of the 8 pipeline stages), `reasoning`.

---

## Tasks

### `GET /api/tasks`

**Query params:** `status` (optional, exact match), `lead_id` (optional, int).

### `POST /api/tasks`

```json
{
  "lead_id": 1,
  "title": "Follow up with lead",
  "description": "Ready to send the AI-generated outreach.",
  "task_type": "Follow-up",
  "due_date": "2026-08-25T00:00:00",
  "status": "Pending"
}
```
`lead_id` is optional (a task can be unattached to any lead). `task_type` is one of
`Follow-up`, `Call`, `Email`, `Research`, `Meeting`, `Other`. `status` is one of `Pending`,
`In Progress`, `Completed`.

### `PUT /api/tasks/{id}`

Partial update, e.g. `{ "status": "Completed" }`. `404` if not found.

---

## Interactions

### `GET /api/interactions`

**Query params:** `lead_id` (optional, int) to scope to one lead.

### `POST /api/interactions`

```json
{ "lead_id": 1, "interaction_type": "Email", "content": "Sent pricing details." }
```
`interaction_type` is one of `Email`, `Phone`, `Meeting`, `LinkedIn`, `Note`, `Other`. Also
updates the lead's `last_contacted_at` timestamp. `404` if the lead doesn't exist.

---

## Workflows

### `GET /api/workflows`

Returns every workflow with computed run statistics.

**Response `200` (one item)**
```json
{
  "id": 1,
  "name": "New Lead Processing",
  "description": "...",
  "trigger_type": "lead_created",
  "enabled": true,
  "created_at": "2026-08-20T08:10:55.618908",
  "steps": [ { "type": "trigger", "name": "lead_created", "params": {} }, "..." ],
  "run_count": 3,
  "success_rate": 66.7,
  "last_run_at": "2026-08-20T09:00:00",
  "last_status": "Completed"
}
```

### `POST /api/workflows`

```json
{
  "name": "Set High Priority",
  "description": "Simple example workflow.",
  "trigger_type": "manual",
  "enabled": true,
  "steps": [
    { "type": "trigger", "name": "manual", "params": {} },
    { "type": "data_action", "name": "set_priority", "params": { "value": "High" } },
    { "type": "data_action", "name": "create_task", "params": { "title": "Follow up now" } },
    { "type": "data_action", "name": "save_result", "params": {} }
  ]
}
```

Step `type` is one of `trigger`, `condition`, `ai_action`, `data_action`. See
`ARCHITECTURE.md` §4 for the full list of valid `name` values per type and the condition
operator set.

### `GET /api/workflows/{id}` / `PUT /api/workflows/{id}` / `DELETE /api/workflows/{id}`

Standard fetch/partial-update/delete. `PUT` accepts any subset of `name`, `description`,
`trigger_type`, `enabled`, `steps`.

### `POST /api/workflows/{id}/run`

```json
{ "lead_id": 1 }
```
`lead_id` is optional - omit it (or pass `null`) to run a workflow that only uses
trigger/condition/data_action steps not tied to a specific lead; any `ai_action` or
lead-scoped `data_action` step will be skipped with a clear reason if there's no lead.

**Response `200` - `WorkflowRunOut`**
```json
{
  "id": 5,
  "workflow_id": 1,
  "lead_id": 1,
  "status": "Completed",
  "result": {
    "log": [
      { "step": "trigger", "name": "lead_created", "status": "info" },
      { "action": "ai_score", "step": "ai_action", "success": false,
        "provider_used": null, "score": 0,
        "error": "AI provider is not configured. Add at least one AI API key in .env." },
      { "step": "condition", "name": "high_score_check",
        "params": { "field": "score", "operator": ">=", "value": 70 }, "passed": false }
    ],
    "stopped_on_condition": true,
    "final_context": { "lead_id": 1, "score": 0, "status": "New", "...": "..." }
  },
  "started_at": "2026-08-20T09:00:00",
  "completed_at": "2026-08-20T09:00:01"
}
```
`status` is `Completed` (every step that ran succeeded, or the run stopped cleanly at a
condition) or `Failed` (at least one action reported failure, e.g. an AI action with no
provider configured).

### `GET /api/workflows/{id}/runs`

Full run history for one workflow, most recent first.

---

## Dashboard

### `GET /api/dashboard/stats`

**Response `200`**
```json
{
  "total_leads": 11,
  "hot_leads": 0,
  "warm_leads": 0,
  "cold_leads": 11,
  "new_leads": 11,
  "qualified_leads": 0,
  "won_leads": 0,
  "lost_leads": 0,
  "pending_tasks": 1,
  "active_workflows": 3,
  "status_distribution": { "New": 11 },
  "score_distribution": { "0-39": 11, "40-69": 0, "70-100": 0 },
  "source_distribution": { "Manual": 1, "CSV Import": 10 },
  "recent_activity": [
    { "type": "interaction", "lead_id": 1, "description": "Email logged",
      "timestamp": "2026-08-20T09:00:00" }
  ]
}
```

---

## Error Format

Validation errors (`422`) follow FastAPI/Pydantic's standard shape:

```json
{
  "detail": [
    { "type": "missing", "loc": ["body", "first_name"], "msg": "Field required" }
  ]
}
```

Not-found and bad-request errors (`404` / `400`) use a simple shape:

```json
{ "detail": "Lead not found." }
```

AI failures are **not** raised as HTTP errors - see the AI section above; they're returned as
`200` responses with `success: false` and a human-readable `error` string, so the frontend
(and any script calling the API) can distinguish "the request itself was invalid" from "the AI
provider(s) were unavailable right now."
