# LeadPilot Nexus - Setup & Run Instructions

This is a standalone, step-by-step operational guide. For a general project overview see
`README.md`; for endpoint details see `API_DOCUMENTATION.md`; for how the system is put
together see `ARCHITECTURE.md`.

---

## 1. What You Need First

- Python **3.11 or newer** installed and on your PATH.
- (Optional, for AI features) an API key from one or more of: OpenAI, Anthropic, Google
  Gemini, Groq. You can skip this entirely - the app runs fully without any AI key, AI actions
  will just report that no provider is configured.
- (Optional, for Windows) Google Chrome - the Windows launcher opens it automatically if
  present, and falls back to your default browser otherwise.

---

## 2. Running on Windows

1. Extract the project ZIP anywhere on your machine. **Avoid running it directly out of a
   OneDrive-synced folder if possible** - see the note at the end of this section.
2. Double-click **`Start App.bat`**.
3. The script will, in order:
   - Confirm it's in the right folder (`app.py` present).
   - Confirm Python is installed.
   - Create a virtual environment in `venv\` if one doesn't already exist, or recreate it if it
     looks broken/incomplete.
   - Install everything in `requirements.txt` into that virtual environment.
   - Create `.env` from `.env.example` automatically if you don't already have one.
   - Start the server in its own console window.
   - Wait for `http://localhost:8000/api/health` to respond.
   - Open the app in Chrome (or your default browser).
4. To add AI provider keys: open the `.env` file that was created in the project folder, fill
   in `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, and/or `GEMINI_API_KEY`, save, then close the
   server window and re-run `Start App.bat`.
5. To stop the app, close the "LeadPilot Nexus Server" console window (or press `Ctrl+C` inside
   it).

**Note on OneDrive:** `Start App.bat` calls `venv\Scripts\python.exe` directly for every step
(it does **not** rely on `venv\Scripts\activate.bat`), specifically because files inside a
virtual environment can be lazily-synced cloud placeholders in a OneDrive Desktop folder and
cause `activate.bat` to fail with a "not recognized" error even when the environment itself is
fine. If you still see install errors in a synced folder, move the project to a local,
non-synced path (e.g. `C:\LeadPilotNexus`) and re-run the script.

---

## 3. Running on macOS

1. Extract the project ZIP anywhere on your machine.
2. Open Terminal and make the launcher executable (macOS blocks execution of downloaded
   scripts by default):
   ```bash
   cd /path/to/leadpilot-nexus
   chmod +x "Start App (Mac).command"
   ```
3. Double-click **`Start App (Mac).command`** in Finder (or run
   `./"Start App (Mac).command"` from Terminal).
   - If macOS still refuses to run it ("cannot be opened because it is from an unidentified
     developer"), right-click the file -> **Open** -> confirm in the dialog that appears.
4. The script performs the same steps as the Windows launcher: creates/validates `venv/`,
   installs dependencies, creates `.env` from `.env.example` if missing, starts the server, and
   opens your browser at `http://localhost:8000`.
5. To add AI provider keys: edit `.env` in the project folder, save, stop the server
   (`Ctrl+C` in the Terminal window), and re-run the script.

---

## 4. Manual Setup (any OS, without the launcher scripts)

```bash
# 1. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate # Windows (PowerShell/cmd): venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your local environment file
cp .env.example .env # Windows: copy .env.example .env
# then edit .env and add any AI provider keys you have

# 4. Run the server (local settings - do not use these on Render)
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Then open `http://localhost:8000` in your browser.

---

## 5. Verifying the App Is Working

- Health check: `http://localhost:8000/api/health` -> should return
  `{"status": "healthy", "application": "LeadPilot Nexus"}`
- Dashboard: `http://localhost:8000/`
- Interactive API docs: `http://localhost:8000/docs`

---

## 6. Loading Sample Data

1. Start the app and open the **Leads** page.
2. Click **Import CSV**.
3. Select `data/sample_leads.csv` from the project folder (10 fictional leads across multiple
   industries).
4. Click **Upload & Import** - you'll see a summary of how many rows were imported/skipped.

---

## 7. Running the Automated Tests

```bash
source venv/bin/activate # Windows: venv\Scripts\activate
pytest -v
```

All 27 tests run without any AI API keys - provider failover is tested with mocked provider
classes, and a temporary SQLite database is created and torn down automatically for each test
session.

---

## 8. Putting the Project on GitHub

```bash
git init
git add .
git commit -m "Initial commit: LeadPilot Nexus"
git branch -M main
git remote add origin https://github.com/<your-username>/leadpilot-nexus.git
git push -u origin main
```

`.gitignore` already excludes `.env`, `venv/`, `__pycache__/`, `*.db`, and `*.sqlite3` - double
check with `git status` before your first commit that none of those are staged.

---

## 9. Deploying to Render

Deploy this as a **Web Service**, not a Static Site.

1. Push the repo to GitHub (step 8).
2. In Render: **New -> Web Service** -> connect your repository. Render will pick up
   `render.yaml` automatically, or you can configure manually:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app:app --host 0.0.0.0 --port $PORT`
3. Under **Environment**, add your secrets (never commit these to GitHub):
   - `OPENAI_API_KEY`
   - `ANTHROPIC_API_KEY`
   - `GEMINI_API_KEY`
   - `GROQ_API_KEY` (optional)
4. Click **Deploy**. When the build finishes, open the generated
   `https://<your-app>.onrender.com` URL.
5. Confirm `/api/health`, the dashboard, and an AI action (if you added a key) all work on the
   live URL.

Full checklist and troubleshooting for Render live in `README.md`.

---

## 10. Common First-Run Questions

- **"Do I need an API key to try this out?"** No - leads, tasks, interactions, CSV
  import/export, the dashboard, and the workflow engine's data actions all work with zero AI
  keys configured. AI-specific actions (analysis, scoring, outreach, etc.) will report that no
  provider is configured until you add at least one key.
- **"Which provider should I add first?"** Any one is enough. The failover order defaults to
  OpenAI -> Anthropic -> Gemini -> Groq (`AI_PROVIDER_PRIORITY` in `.env`), but if you only
  configure Gemini, for example, Gemini is used for every "Auto" AI request.
- **"Where is my data stored?"** In a local SQLite file at `data/leadpilot.db`. It's created
  automatically on first run and excluded from Git.
