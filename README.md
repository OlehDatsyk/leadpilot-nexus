# LeadPilot Nexus

> **Live demo:** [leadpilot-nexus.onrender.com](https://leadpilot-nexus.onrender.com) · **Repository:** [OlehDatsyk/leadpilot-nexus](https://github.com/OlehDatsyk/leadpilot-nexus)
>
> Hosted on Render's free plan, so the first visit after a quiet spell can take up to a minute while the service wakes up.

**AI-powered lead management and sales automation platform with multi-provider AI support.**

Author: **Oleh Datsyk**

LeadPilot Nexus is a full-stack, self-hosted CRM + AI sales automation platform. It manages
leads end-to-end (create, import, search, filter, edit, delete), runs real AI-powered analysis,
scoring, outreach and follow-up generation across **three interchangeable AI providers with
automatic failover**, and executes a real (not fake) workflow automation engine that chains AI
and data actions together with conditional logic.

> **Project documentation set** - this README is the general overview. For other needs, see:
> - **[`INSTRUCTION.md`](INSTRUCTION.md)** - standalone, step-by-step setup/run/deploy guide
> - **[`API_DOCUMENTATION.md`](API_DOCUMENTATION.md)** - full REST API reference with examples
> - **[`ARCHITECTURE.md`](ARCHITECTURE.md)** - system design, AI failover internals, automation engine, schema
> - **[`PROJECT_REVIEW.md`](PROJECT_REVIEW.md)** - verification log, feature checklist, known limitations, security review

---

## Table of Contents

1. [Features](#features)
2. [AI Capabilities](#ai-capabilities)
3. [Multi-Provider AI Architecture](#multi-provider-ai-architecture)
4. [Automation Engine](#automation-engine)
5. [Database](#database)
6. [Technology Stack](#technology-stack)
7. [Project Structure](#project-structure)
8. [Installation](#installation)
9. [Environment Variables](#environment-variables)
10. [API Documentation](#api-documentation)
11. [Running Locally](#running-locally)
12. [GitHub Setup](#github-setup)
13. [Render Deployment](#render-deployment)
14. [Troubleshooting](#troubleshooting)
15. [Security](#security)
16. [Cost Control](#cost-control)
17. [Future Improvements](#future-improvements)
18. [Author](#author)

---

## Features

- Manual lead creation, CSV import (with per-row validation and an import summary), and CSV
  export.
- Full lead table with search, filtering (status, priority, score classification, source),
  sorting and pagination.
- Lead detail page: contact & company info, AI classification, notes, tags, interaction
  timeline, tasks, AI analysis history, and workflow run history.
- Interaction logging (Email, Phone, Meeting, LinkedIn, Note, Other) with chronological history.
- Task management (Follow-up, Call, Email, Research, Meeting, Other) with Pending / In Progress
  / Completed statuses.
- A real, executing workflow automation engine with a visual step builder (triggers, conditions,
  AI actions, data actions).
- Dashboard with KPI cards, lead status / score / source charts, AI provider status, and recent
  activity.
- AI Provider status page showing which providers are configured (never showing API keys).
- Runs and stays fully functional with **zero** AI keys configured - AI actions simply report
  that no provider is available instead of crashing anything.

## AI Capabilities

All AI features return structured JSON and are backed by centralized prompts
(`ai/prompts.py`):

- **Full Lead Analysis** - summary, customer profile, pain points, buying signals, risk
  factors, recommended approach, recommended next action.
- **AI Lead Scoring** - 0-100 score, Cold/Warm/Hot classification, reasoning, recommended
  action. Updates the lead's `score` and `classification` fields.
- **Personalized Outreach Generator** - Email, LinkedIn message, Short follow-up, Sales
  introduction, or Product pitch, with selectable Tone (Professional / Friendly / Concise /
  Persuasive) and Length (Short / Medium / Long).
- **Follow-Up Generator** - considers the previous message, lead status, days since last
  interaction, and previous response.
- **Lead Summary** - concise history summary for a rep about to make contact.
- **Next Best Action** - recommends one of: Contact now, Send email, Follow up later, Research
  company, Change priority, Mark as qualified, Mark as inactive, Schedule follow-up - with
  reasoning.
- **Lead Classification** - classifies into New / Contacted / Engaged / Qualified / Proposal /
  Won / Lost / Inactive and updates the lead's status.

Every AI response is validated as JSON; malformed output is cleaned/re-parsed where possible,
and a failure on one provider automatically falls through to the next configured provider.

## Multi-Provider AI Architecture

```
AIProvider (ai/base.py)
    |
    +-- OpenAIProvider (ai/openai_provider.py)
    +-- AnthropicProvider (ai/anthropic_provider.py)
    +-- GeminiProvider (ai/gemini_provider.py)
    +-- GroqProvider (ai/groq_provider.py) -- optional 4th provider
```

The rest of the application (routes, services, automation engine) never imports a vendor SDK
directly - everything goes through `ai/router.py`'s `AIRouter`, which is the **only** place that
knows how to pick a provider and fail over between them.

**Failover behaviour:**

- If a specific provider is requested, only that provider is tried.
- If `"auto"` is requested (the default), providers are tried in priority order
  (`AI_PROVIDER_PRIORITY`, default `openai,anthropic,gemini,groq`) until one succeeds or the
  attempt limit (`max_provider_attempts`, default 3) is reached.
- A missing key, invalid key, quota error, timeout, provider error, or malformed JSON response
  all trigger a move to the next provider - nothing crashes the request.
- If nothing succeeds, the API returns a friendly error:
  `"All configured AI providers are currently unavailable."` (or, if no key is configured at
  all: `"AI provider is not configured. Add at least one AI API key in .env."`)
- The UI always shows **which provider actually processed the request** (`AI Provider Used: ...`)
  plus a full attempt log.
- `GET /api/ai/providers` reports configured/not-configured status per provider (never the key
  itself) plus the failover priority order.

## Automation Engine

Workflows are stored as an ordered list of steps (`automation/engine.py`,
`automation/actions.py`, `automation/conditions.py`) and **actually execute** - there is no fake
"coming soon" UI anywhere in this project.

Step types:

- `trigger` - informational marker for when a workflow would fire automatically
  (`lead_created`, `inactive_lead`, or `manual`).
- `condition` - declarative check, e.g. `{"field": "score", "operator": ">=", "value": 70}`.
  If a condition fails, the workflow stops cleanly (without marking the whole run as failed).
- `ai_action` - calls a real AI feature (`analyze_lead`, `score_lead`, `classify_lead`,
  `generate_outreach`, `generate_followup`) through the AI router.
- `data_action` - mutates the database directly (`set_priority`, `set_status`, `create_task`,
  `save_result`).

Two workflows are seeded automatically on first run:

```
NEW LEAD PROCESSING INACTIVE LEAD RE-ENGAGEMENT
lead_created lead_inactive
  -> analyze_lead -> IF inactive_days > 7
  -> score_lead -> analyze_lead
  -> classify_lead -> generate_followup
  -> IF score >= 70 -> create_task
  -> set_priority = High -> save_result
  -> generate_outreach
  -> create_task
  -> save_result
```

The **Workflow Builder** (`/workflows`) lets you create your own workflows from the same four
step types, run them on demand against any lead, enable/disable them, and view a full
automation log of every run (status, provider used, per-step results).

## Database

SQLite (via SQLAlchemy ORM) for zero-config local development and easy Render deployment. Models
live in `models.py`, Pydantic I/O schemas in `schemas.py`, and all queries in `crud.py` - no
database logic lives inside route handlers.

| Model         | Purpose                                                            |
|---------------|---------------------------------------------------------------------|
| `Lead`        | Core CRM record - contact, company, status, priority, score, tags   |
| `Interaction` | Timestamped interaction log entries tied to a lead                  |
| `AIAnalysis`  | Every AI call's provider, type, JSON result and score, for history  |
| `Workflow`    | A named, versioned automation definition (steps stored as JSON)     |
| `WorkflowRun` | One execution of a workflow (status, per-step log, timestamps)      |
| `Task`        | Follow-up / call / email / research / meeting tasks                 |

## Technology Stack

- **Backend:** FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2
- **AI SDKs:** `openai`, `anthropic`, `google-genai` (Groq reuses the OpenAI-compatible SDK)
- **Frontend:** Jinja2 server-rendered templates, vanilla JavaScript, Chart.js (via CDN)
- **Database:** SQLite
- **Testing:** pytest + FastAPI TestClient
- **Deployment:** Render Web Service (or any host that can run `uvicorn app:app`)

## Project Structure

```
leadpilot-nexus/
├── app.py # FastAPI app entry point (app:app)
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── render.yaml
├── Start App.bat # Windows launcher
├── Start App (Mac).command # macOS launcher
├── .python-version
│
├── database.py # Engine / session / init_db()
├── models.py # SQLAlchemy ORM models
├── schemas.py # Pydantic request/response schemas
├── crud.py # All database queries
├── config.py # Environment-driven settings
├── logging_config.py # Logging setup (never logs API keys)
│
├── ai/
│   ├── base.py # AIProvider abstract base + JSON parsing
│   ├── openai_provider.py
│   ├── anthropic_provider.py
│   ├── gemini_provider.py
│   ├── groq_provider.py # optional 4th provider
│   ├── router.py # AIRouter: provider selection + failover
│   └── prompts.py # Centralized prompt templates
│
├── automation/
│   ├── engine.py # Workflow execution engine
│   ├── conditions.py # Condition evaluation
│   ├── actions.py # AI + data action executors
│   └── workflows.py # Seeded default workflow templates
│
├── routes/
│   ├── leads.py, ai.py, workflows.py, tasks.py, interactions.py,
│   └── dashboard.py, pages.py # HTML page routes
│
├── services/
│   ├── lead_service.py, csv_service.py, ai_service.py, workflow_service.py
│
├── templates/ # Jinja2 templates (base + 9 pages)
├── static/css/style.css, static/js/*.js
├── data/sample_leads.csv, data/.gitkeep
└── tests/test_health.py, test_leads.py, test_ai.py, test_workflows.py
```

## Installation

### Requirements

- Python 3.11+
- (Optional) API keys for OpenAI, Anthropic, and/or Google Gemini - the app runs fully without
  any of them, just with AI features disabled.

### Windows

1. Extract the project folder anywhere on your machine.
2. (Optional) Copy `.env.example` to `.env` and add your API keys - or just run the script below
   and it will create `.env` for you automatically.
3. Double-click **`Start App.bat`**.
4. The script creates/validates a virtual environment, installs dependencies, starts the server,
   waits for `/api/health`, and opens Chrome (or your default browser) automatically at
   `http://localhost:8000`.

### macOS

1. Extract the project folder anywhere on your machine.
2. Add your API keys to `.env` (or let the script create one from `.env.example`).
3. Make the launcher executable (macOS blocks execution of downloaded scripts by default):
   ```bash
   chmod +x "Start App (Mac).command"
   ```
4. Double-click **`Start App (Mac).command`** in Finder (or run it from Terminal).
5. Open `http://localhost:8000` in your browser (it also opens automatically).

### Manual setup (any OS)

```bash
python3 -m venv venv
source venv/bin/activate # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env # Windows: copy .env.example .env
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

### Importing sample data

Once the app is running, go to **Leads -> Import CSV** and upload `data/sample_leads.csv`
(10 fictional leads across multiple industries) to explore the app with realistic data.

## Environment Variables

Copy `.env.example` to `.env` and fill in what you have. **The app starts and works fully with
none of the AI keys set** - AI actions will simply report that no provider is configured.

| Variable                 | Required | Description                                              |
|---------------------------|:--------:|------------------------------------------------------------|
| `OPENAI_API_KEY`          | No       | Enables the OpenAI provider                               |
| `ANTHROPIC_API_KEY`       | No       | Enables the Anthropic Claude provider                     |
| `GEMINI_API_KEY`          | No       | Enables the Google Gemini provider                        |
| `GROQ_API_KEY`            | No       | Enables the optional Groq provider                        |
| `AI_PROVIDER_PRIORITY`    | No       | Failover order, default `openai,anthropic,gemini,groq`    |
| `OPENAI_MODEL`            | No       | Default `gpt-4o-mini`                                     |
| `ANTHROPIC_MODEL`         | No       | Default `claude-3-5-sonnet-20241022`                       |
| `GEMINI_MODEL`            | No       | Default `gemini-1.5-flash`                                |
| `GROQ_MODEL`              | No       | Default `llama-3.3-70b-versatile`                          |
| `PORT`                    | No       | Local default `8000`; Render sets this automatically       |
| `DATABASE_URL`            | No       | Default `sqlite:///./data/leadpilot.db`                    |
| `APP_ENV`                 | No       | `development` / `production`                              |
| `LOG_LEVEL`               | No       | Default `INFO`                                             |

**Never** commit a real `.env` file. API keys are read only from environment variables, never
hardcoded, never stored in the database, never returned by any API response, and never printed
to logs.

## API Documentation

Interactive API documentation is generated automatically by FastAPI and works both locally and
on Render:

- Swagger UI: `/docs`
- ReDoc: `/redoc`

Key endpoints:

```
GET    /api/health
GET    /api/leads POST /api/leads
GET    /api/leads/{id} PUT /api/leads/{id} DELETE /api/leads/{id}
POST   /api/leads/import GET /api/leads/export
POST   /api/leads/{id}/analyse POST /api/leads/{id}/score
POST   /api/leads/{id}/outreach POST /api/leads/{id}/followup
POST   /api/leads/{id}/summary POST /api/leads/{id}/next-action
POST   /api/leads/{id}/classify
GET    /api/interactions POST /api/interactions
GET    /api/tasks POST /api/tasks PUT /api/tasks/{id}
GET    /api/workflows POST /api/workflows PUT /api/workflows/{id} DELETE /api/workflows/{id}
POST   /api/workflows/{id}/run GET /api/workflows/{id}/runs
GET    /api/ai/providers
GET    /api/dashboard/stats
```

## Running Locally

**Local configuration (do not mix with Render configuration):**

- Host: `127.0.0.1`
- Port: `8000`
- URL: `http://localhost:8000`
- Command: `uvicorn app:app --host 127.0.0.1 --port 8000 --reload`

Health check: `http://localhost:8000/api/health`

### Running tests

```bash
source venv/bin/activate # Windows: venv\Scripts\activate
pytest
```

Tests do not require any AI API keys - the AI router's failover logic is tested with mocked
provider classes, and a temporary SQLite database is used for every test run.
GitHub Actions runs them on every push to `main` and every pull request.

## GitHub Setup

```bash
git init
git add .
git commit -m "Initial commit: LeadPilot Nexus"
git branch -M main
git remote add origin https://github.com/<your-username>/leadpilot-nexus.git
git push -u origin main
```

`.gitignore` already excludes `.env`, `venv/`, `__pycache__/`, `*.db`, `*.sqlite3`, and other
temporary files - **never** commit your `.env` file or real API keys.

## Render Deployment

**Important:** deploy this project as a **Web Service**, not a Static Site - it has a real
Python/FastAPI backend.

1. Push the repository to GitHub (see above).
2. In the Render dashboard, click **New -> Web Service** and connect your GitHub repository
   (Render will detect `render.yaml` automatically, or configure manually with the settings
   below).
3. **Build Command:**
   ```
   pip install -r requirements.txt
   ```
4. **Start Command:**
   ```
   uvicorn app:app --host 0.0.0.0 --port $PORT
   ```
5. Under **Environment**, add your secrets as Environment Variables (do **not** put them in
   GitHub or `render.yaml`):
   - `OPENAI_API_KEY`
   - `ANTHROPIC_API_KEY`
   - `GEMINI_API_KEY`
   - `GROQ_API_KEY` (optional)
6. Click **Deploy**. Once the build finishes, open the generated `https://<your-app>.onrender.com`
   URL.

**Render configuration (do not mix with local configuration):**

- Host: `0.0.0.0`
- Port: `$PORT` (provided by Render)
- Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`

### Render Checklist

```
[ ] GitHub repository created
[ ] requirements.txt in root
[ ] app.py in root
[ ] .env NOT committed
[ ] Web Service selected (not Static Site)
[ ] Build Command:  pip install -r requirements.txt
[ ] Start Command:  uvicorn app:app --host 0.0.0.0 --port $PORT
[ ] OPENAI_API_KEY added in Render Environment Variables
[ ] ANTHROPIC_API_KEY added in Render Environment Variables
[ ] GEMINI_API_KEY added in Render Environment Variables
[ ] Deploy
[ ] Open the generated Render URL
[ ] Test /api/health
[ ] Test the dashboard loads
[ ] Test an AI action (e.g. Analyse with AI on a lead)
```

## Troubleshooting

- **"No module named 'app'" / `uvicorn main:app` fails on Render** - the FastAPI object is named
  `app` inside `app.py` at the repository root; the correct command is always
  `uvicorn app:app --host 0.0.0.0 --port $PORT`.
- **AI actions say "AI provider is not configured"** - add at least one of `OPENAI_API_KEY`,
  `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY` to your `.env` (locally) or Render Environment
  Variables (in production), then restart the app.
- **Chrome doesn't open automatically on Windows** - `Start App.bat` falls back to your default
  browser automatically; you can also just navigate to `http://localhost:8000` manually.
- **`"venv\Scripts\activate.bat" is not recognized as an internal or external command`** -
  `Start App.bat` no longer depends on `activate.bat` at all; it calls
  `venv\Scripts\python.exe` directly for every step, which sidesteps this error entirely
  (it was most often seen in folders synced by OneDrive, where files inside `venv\Scripts\`
  can be cloud placeholders). If you still hit dependency-install errors in a synced folder,
  moving the project to a local, non-synced path (e.g. `C:\LeadPilotNexus`) is the most
  reliable fix.
- **macOS says the script "cannot be opened because it is from an unidentified developer"** -
  right-click the file, choose **Open**, then confirm, or run
  `chmod +x "Start App (Mac).command"` from Terminal first.
- **Database looks empty after restarting** - the SQLite file lives at `data/leadpilot.db`
  locally; on Render's free tier, disk storage is ephemeral across deploys, so data may reset
  when the service redeploys. For persistent production data, attach a Render Disk or migrate to
  a managed Postgres database.
- **Port already in use locally** - another process is using port 8000; stop it or run
  `uvicorn app:app --host 127.0.0.1 --port 8001 --reload` instead.

## Security

- API keys are read only from environment variables - never hardcoded, never committed, never
  logged, never stored in the database, and never included in any API response or frontend
  JavaScript.
- `.gitignore` excludes `.env`, `venv/`, `__pycache__/`, `*.db`, `*.sqlite3`, and other temporary
  files.
- All request bodies are validated with Pydantic schemas.
- CSV imports are validated row-by-row; a malformed row is skipped and reported, never allowed to
  crash the import or execute code.
- No arbitrary code execution paths are exposed anywhere in the application.

## Cost Control

- AI calls only happen when explicitly requested by a user action or a workflow step - nothing
  calls all providers "just in case."
- "Auto" mode tries at most `max_provider_attempts` (default 3) providers per request, not every
  configured provider blindly.
- CSV imports are capped at `max_csv_rows` (default 2000) rows per upload.
- Prompts are capped at `max_prompt_chars` (default 12,000 characters) before being sent to a
  provider.
- Workflows execute a fixed, finite list of steps - there are no infinite loops or automatic
  retry storms.
- **Using OpenAI, Anthropic, Gemini, or Groq may incur charges on your own account** according to
  each provider's pricing - LeadPilot Nexus does not control or discount those costs.

## Future Improvements

- Multi-user authentication and per-user lead ownership.
- Postgres support for durable production storage on Render.
- Scheduled/cron-triggered automatic execution of the "Inactive Lead Re-engagement" workflow.
- Email/SMS sending integration (currently outreach/follow-up text is generated but not
  auto-sent, by design, to avoid unintended real-world messages).
- Richer drag-and-drop workflow builder UI.

## Author

**Oleh Datsyk**
Project: **LeadPilot Nexus**
"AI-powered lead management and sales automation platform with multi-provider AI support."

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Oleh Datsyk.
