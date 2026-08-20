#!/bin/bash
# LeadPilot Nexus - macOS launcher
# (Was made by Oleh Datsyk)
#
# If macOS blocks this script from running, first run:
#   chmod +x "Start App (Mac).command"
# then double-click it again. See README.md for details.

set -e

echo "============================================================"
echo "  LeadPilot Nexus - AI Lead Management & Sales Automation"
echo "  (Was made by Oleh Datsyk)"
echo "============================================================"
echo ""

# ---------------------------------------------------------------
# 1. cd to the project directory (folder this script lives in)
# ---------------------------------------------------------------
cd "$(dirname "$0")"
echo "[1/11] Working directory: $(pwd)"

# ---------------------------------------------------------------
# 2. Check app.py exists
# ---------------------------------------------------------------
if [ ! -f "app.py" ]; then
    echo ""
    echo "ERROR: app.py was not found in this folder."
    echo "Please make sure this script is inside the LeadPilot Nexus project folder."
    echo ""
    read -p "Press Enter to close..."
    exit 1
fi
echo "[2/11] app.py found."

# ---------------------------------------------------------------
# 3. Check Python 3 is installed
# ---------------------------------------------------------------
PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
fi

if [ -z "$PYTHON_BIN" ]; then
    echo ""
    echo "ERROR: Python 3 was not found."
    echo "Please install Python 3.11+ from https://www.python.org/downloads/"
    echo ""
    read -p "Press Enter to close..."
    exit 1
fi
echo "[3/11] Python found: $($PYTHON_BIN --version)"

# ---------------------------------------------------------------
# 4. Create venv if missing (recreate if it looks broken/incomplete)
#
# NOTE: like the Windows launcher, this script calls "venv/bin/python"
# directly for every step instead of "source venv/bin/activate". That
# avoids any quirks with shells, cloud-synced folders (e.g. iCloud
# Desktop sync), or restrictive execution policies interfering with
# the activation script, and behaves identically either way.
# ---------------------------------------------------------------
VENV_PY="$(pwd)/venv/bin/python"

VENV_OK=0
if [ -f "$VENV_PY" ] && "$VENV_PY" -c "import sys" >/dev/null 2>&1; then
    VENV_OK=1
fi

if [ "$VENV_OK" = "1" ]; then
    echo "[4/11] Existing virtual environment looks valid."
else
    if [ -d "venv" ]; then
        echo "[4/11] Existing virtual environment looks broken or incomplete. Recreating it..."
        rm -rf venv
    else
        echo "[4/11] No virtual environment found."
    fi
    echo "        Creating a new virtual environment..."
    $PYTHON_BIN -m venv venv
    if [ ! -f "$VENV_PY" ]; then
        echo ""
        echo "ERROR: Virtual environment was created but $VENV_PY is still missing."
        echo "Check that you have permission to write to this folder and try again."
        echo ""
        read -p "Press Enter to close..."
        exit 1
    fi
fi

echo "[5/11] Using virtual environment interpreter: $VENV_PY"

# ---------------------------------------------------------------
# 6. Install requirements
# ---------------------------------------------------------------
echo "[6/11] Upgrading pip and installing dependencies (this can take a minute)..."
"$VENV_PY" -m pip install --upgrade pip >/dev/null
"$VENV_PY" -m pip install -r requirements.txt

# ---------------------------------------------------------------
# 7/8. Check .env, create from .env.example if missing
# ---------------------------------------------------------------
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo "[7/11] No .env file found - creating one from .env.example."
        cp ".env.example" ".env"
        echo "        Please edit .env and add your AI provider API keys, then re-run this script."
    else
        echo "[7/11] WARNING: No .env or .env.example file found. Continuing without one."
    fi
else
    echo "[7/11] .env file found."
fi

# ---------------------------------------------------------------
# 9. Start FastAPI (local settings: 127.0.0.1:8000)
# ---------------------------------------------------------------
echo "[8/11] Starting LeadPilot Nexus server..."
echo ""
echo "------------------------------------------------------------"
echo "  Local URL:   http://localhost:8000"
echo "  Health check: http://localhost:8000/api/health"
echo "  API docs:    http://localhost:8000/docs"
echo "  Press CTRL+C to stop the server."
echo "------------------------------------------------------------"
echo ""

# Try to open the browser shortly after the server starts.
( sleep 3 && open "http://localhost:8000" >/dev/null 2>&1 ) &

# Keep the terminal open even if uvicorn exits with an error.
"$VENV_PY" -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload
STATUS=$?

if [ $STATUS -ne 0 ]; then
    echo ""
    echo "The server stopped with an error (exit code $STATUS)."
    echo "Review the messages above for details."
fi

read -p "Press Enter to close this window..."
