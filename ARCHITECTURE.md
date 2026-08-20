# LeadPilot Nexus - Architecture

## 1. High-Level Overview

LeadPilot Nexus is a single-process FastAPI application: one Python web server serves both the
JSON REST API and the server-rendered HTML dashboard, backed by a local SQLite database. There
is no separate frontend build step and no external services required to run it (AI providers
are optional and the app degrades gracefully without them).

```
                         ┌─────────────────────────────┐
                         │           Browser            │
                         │  (Jinja2 pages + vanilla JS)  │
                         └───────────────┬──────────────┘
                                          │ HTTP
                         ┌───────────────▼──────────────┐
                         │         FastAPI app.py         │
                         │  routes/  (leads, ai, workflows,│
                         │  tasks, interactions, dashboard,│
                         │  pages)                         │
                         └───────┬───────────────┬────────┘
                                 │               │
                   ┌─────────────▼───┐   ┌───────▼─────────────┐
                   │  services/       │   │  automation/         │
                   │  lead_service,   │   │  engine, conditions, │
                   │  csv_service,    │   │  actions, workflows   │
                   │  ai_service,     │   └───────┬──────────────┘
                   │  workflow_service│           │
                   └───────┬──────────┘           │
                           │                       │
                   ┌───────▼───────┐       ┌───────▼───────┐
                   │  crud.py       │       │  ai/router.py  │
                   │  (SQLAlchemy   │       │  (failover     │
                   │   queries)     │       │   across       │
                   └───────┬────────┘       │   providers)   │
                           │                 └───────┬────────┘
                   ┌───────▼────────┐        ┌────────▼─────────────┐
                   │ models.py /     │        │ OpenAI / Anthropic /  │
                   │ database.py     │        │ Gemini / Groq SDKs    │
                   │ (SQLite)        │        │ (only called when     │
                   └────────────────┘        │  a key is configured) │
                                              └───────────────────────┘
```

## 2. Layering Principles

The codebase is deliberately layered so that no single file mixes concerns:

- **`routes/`** - thin FastAPI route handlers. They validate input via Pydantic (`schemas.py`),
  call into `services/` or `crud.py`, and shape the HTTP response. They contain no business
  logic or SQL.
- **`services/`** - orchestration logic that sits above raw CRUD: importing/exporting CSVs,
  running AI features against a lead and persisting the result, triggering workflows when a
  lead is created, serializing a workflow with its run statistics.
- **`crud.py`** - the only place that talks to the database directly via SQLAlchemy. Keeping
  every query here (rather than scattered through routes) makes the data-access layer easy to
  read, test, and change independently of the API surface.
- **`models.py` / `schemas.py`** - a strict separation between the SQLAlchemy ORM models
  (database shape) and the Pydantic schemas (API request/response shape). A model is never
  returned directly from an endpoint; it's always converted through a schema.
- **`ai/`** - the AI provider abstraction (see §3).
- **`automation/`** - the workflow engine (see §4).

This means, for example, that adding a fifth AI provider only touches `ai/`, and adding a new
workflow action only touches `automation/actions.py` - neither requires changing route code.

## 3. AI Provider Abstraction & Failover

### 3.1 Class hierarchy

```
AIProvider (ai/base.py, abstract)
    |
    +-- OpenAIProvider      (ai/openai_provider.py)
    +-- AnthropicProvider   (ai/anthropic_provider.py)
    +-- GeminiProvider      (ai/gemini_provider.py)
    +-- GroqProvider        (ai/groq_provider.py)
```

Every provider implements a single method, `_call_model(system_prompt, user_prompt) -> str`,
that wraps the vendor SDK call. The base class's `generate()` method wraps that call with:

- a "not configured" short-circuit if no API key is present,
- a catch-all around vendor SDK exceptions, normalized into `AIProviderError`,
- JSON extraction/cleanup (`_parse_json`) that strips markdown code fences and falls back to
  regex-extracting the first `{...}` block, so minor formatting deviations from the model don't
  cause a hard failure.

### 3.2 Routing & failover

`ai/router.py`'s `AIRouter` is the **only** component in the application that decides which
concrete provider handles a request. It is constructed once at import time
(`ai_router = AIRouter()`) and holds one instance of each of the four provider classes.

```
AIRouter.run(system_prompt, user_prompt, preferred="auto")
    │
    ├─ preferred != "auto"?  ->  try only that provider, return its result or its error.
    │
    └─ preferred == "auto":
           for provider_name in priority_order (from AI_PROVIDER_PRIORITY):
               if not provider.is_configured(): record "skipped", continue
               try:
                   response = provider.generate(...)
                   return success, provider_used=provider_name, data=response.data
               except AIProviderError:
                   record "failed", continue
           # every attempt exhausted
           return success=False, error="All configured AI providers are currently unavailable."
```

Every attempt (skipped / success / failed, with the failure reason) is captured in an
`attempts` list that is returned all the way up to the API response and rendered in the UI, so
a user can always see exactly what happened - including which provider actually produced the
result they're looking at ("AI Provider Used: Anthropic Claude").

Failure causes that are all handled the same way (move to the next provider, never crash):
missing API key, invalid API key, quota/rate-limit errors, network timeouts, vendor-side
errors, and malformed/non-JSON responses.

### 3.3 Why an abstraction layer instead of calling providers directly

- **Swap-ability** - `services/ai_service.py` and `automation/actions.py` call
  `ai_router.run(...)`, never `OpenAI()` or `anthropic.Anthropic()` directly. Adding a fifth
  provider means writing one new class and registering it in `AIRouter.__init__`; nothing else
  in the app changes.
  changes.
- **Consistent behavior** - JSON parsing/cleanup, timeout handling, and error normalization
  happen once in `ai/base.py`, not once per call site.
- **Testability** - `tests/test_ai.py` swaps in fake provider classes to deterministically test
  failover logic (first-provider-success, fail-to-second, skip-unconfigured, all-fail) without
  needing real network calls or API keys.

## 4. Automation / Workflow Engine

### 4.1 Data model

A `Workflow` stores its steps as JSON in `Workflow.definition = {"steps": [...]}`. Each step is
one of four types:

| Type          | Purpose                                                                 |
|---------------|--------------------------------------------------------------------------|
| `trigger`     | Informational marker for what should fire this workflow automatically (`lead_created`, `inactive_lead`, or `manual`). Skipped during execution - it documents intent, not behavior. |
| `condition`   | A declarative check evaluated against the current run's context, e.g. `{"field": "score", "operator": ">=", "value": 70}`. If it evaluates false, the run stops cleanly. |
| `ai_action`   | Calls one real AI feature through `ai/router.py` against the lead (`analyze_lead`, `score_lead`, `classify_lead`, `generate_outreach`, `generate_followup`). |
| `data_action` | Mutates the database directly (`set_priority`, `set_status`, `create_task`, `save_result`). |

### 4.2 Execution flow (`automation/engine.py: run_workflow`)

```
1. Create a WorkflowRun row (status=Running).
2. Build a context dict from the lead: {score, status, priority, classification,
   source, company, inactive_days, ...}.
3. For each step in order:
     trigger      -> log and continue
     condition    -> evaluate_condition(params, context); if false, stop the loop
                      (run is not marked failed just for this - it's a normal, expected
                      early exit) and record stopped_on_condition=True
     ai_action    -> look up the action function in automation/actions.py,
                      call it, merge any produced values back into context
                      (e.g. after score_lead, context["score"] is updated so a later
                      condition step can use the fresh value)
     data_action  -> same lookup/call pattern, but mutates the Lead/Task rows directly
4. Mark the WorkflowRun Completed (all steps succeeded or condition stopped it) or
   Failed (any action explicitly failed, e.g. because no AI provider is configured),
   and persist the full step-by-step log as JSON on the run.
```

Conditions are evaluated with a small fixed operator set (`==`, `!=`, `>`, `>=`, `<`, `<=`,
`contains`, `in`) in `automation/conditions.py`, deliberately kept simple and declarative rather
than allowing arbitrary code - a condition can never execute anything beyond a comparison.

### 4.3 Default seeded workflows

Two workflows are created automatically the first time the database initializes
(`automation/workflows.py`, seeded via `services/workflow_service.py: seed_default_workflows`):

- **New Lead Processing** - analyze -> score -> classify -> *if score ≥ 70* -> set priority High ->
  generate outreach -> create a follow-up task -> save result.
- **Inactive Lead Re-engagement** - *if inactive more than 7 days* -> analyze -> generate
  follow-up -> create a re-engagement task -> save result.

Both are visible and editable from the **Workflows** page, and users can build entirely new
workflows from the same four step types through the in-app builder.

## 5. Database Schema

SQLite via SQLAlchemy 2.0 ORM (`models.py`). Six tables:

```
Lead ─┬───< Interaction        (1 lead : many interactions)
      ├───< AIAnalysis         (1 lead : many AI analysis records, one per AI call)
      ├───< Task               (1 lead : many tasks; a task's lead_id may also be NULL)
      └───< WorkflowRun        (1 lead : many workflow runs)

Workflow ───< WorkflowRun       (1 workflow : many runs)
```

- `Lead` carries the full CRM record: contact info, company info, `status` (New / Contacted /
  Engaged / Qualified / Proposal / Won / Lost / Inactive), `priority` (Low/Medium/High),
  `classification` (Cold/Warm/Hot, derived from `score`), and free-text `tags`/`notes`.
- `AIAnalysis.result` stores the raw JSON returned by whichever provider handled the request,
  along with which `provider` and `analysis_type` produced it - this is what powers the "AI
  Analysis History" section on a lead's detail page.
- `WorkflowRun.result` stores the full step-by-step execution log (see §4.2) as JSON, which
  powers the Automation Log on the Workflows page.

No database logic lives outside `crud.py` / `database.py` / `models.py` - routes and services
never construct raw SQL or touch the SQLAlchemy session directly beyond what `crud.py` exposes.

## 6. Request Lifecycle Example: Running an AI Action

```
Browser: click "Analyse with AI" on a lead's page
   -> POST /api/leads/{id}/analyse  { "provider": "auto" }

routes/ai.py: analyse_lead()
   -> loads the Lead via crud.get_lead() (404 if missing)
   -> calls services.ai_service.run_lead_analysis(db, lead, provider="auto")

services/ai_service.py: run_lead_analysis()
   -> builds the lead + interaction context dict
   -> builds (system_prompt, user_prompt) via ai/prompts.py: lead_analysis_prompt()
   -> calls ai_router.run(system, user, preferred="auto")
        -> tries OpenAI, Anthropic, Gemini, Groq in priority order until one succeeds
          or all fail (see §3.2)
   -> persists an AIAnalysis row either way (success with the parsed JSON, or failure
     with the error + attempt log) so the history page always reflects what happened
   -> returns an AIFeatureResult(success, provider_used, data, attempts, error)

routes/ai.py: wraps that into schemas.AIResultOut and returns it as JSON

Browser: renders "AI Provider Used: <name>" + the structured result, or a clean
   error message if every provider failed / none were configured
```

## 7. Frontend Architecture

- FastAPI serves server-rendered Jinja2 templates (`templates/`) for every page; there is no
  separate SPA build. `templates/base.html` defines the sidebar/topbar shell and every page
  extends it.
- Each page fetches its own data client-side from the JSON API (`static/js/app.js` provides a
  small shared `LP.api()` fetch wrapper plus badge/formatting helpers) - this keeps the HTML
  templates simple while still giving a responsive, no-full-reload experience for actions like
  creating a lead or running a workflow.
- `static/css/style.css` is a single hand-written stylesheet (dark, SaaS-style) with no build
  step or CSS framework dependency, keeping the project's only external runtime dependency to
  Chart.js (loaded from a CDN) for the dashboard's charts.

## 8. Deployment Model

- **Local:** `uvicorn app:app --host 127.0.0.1 --port 8000 --reload`, SQLite file at
  `data/leadpilot.db`.
- **Render:** `uvicorn app:app --host 0.0.0.0 --port $PORT` as a Web Service, same SQLite file
  (ephemeral on the free tier - see the Troubleshooting section of `README.md` for durable
  storage options), secrets supplied via Render Environment Variables rather than committed
  files.

The `app` object is defined once in `app.py` at the repository root specifically so the same
start command (`uvicorn app:app ...`) works unmodified in both environments - only the host and
port differ.

## 9. Key Design Decisions & Trade-offs

- **SQLite over Postgres** - chosen for a zero-setup local run and simple Render deployment,
  at the cost of the free tier's ephemeral disk. Swapping `DATABASE_URL` to a Postgres
  connection string is the only change needed to move to a managed database, since all access
  goes through SQLAlchemy.
- **Server-rendered pages + fetch-based JS over a SPA framework** - keeps the project
  dependency-light and easy to read end-to-end for a portfolio review, while still feeling
  responsive because every page loads its data asynchronously after the initial render.
- **JSON-in-a-column for `Workflow.definition` and `WorkflowRun.result`** - workflow shapes and
  run logs are naturally tree-structured and don't need to be queried by their internal fields,
  so a JSON column avoids an explosion of join tables for what is fundamentally a small,
  self-contained document per row.
- **No automatic scheduler for the "inactive lead" workflow** - triggering it currently requires
  a manual "Run Now" click (or an API call) rather than a background cron job, to avoid running
  a long-lived background process inside the same web dyno. Documented as a natural next step in
  the README's Future Improvements section.
