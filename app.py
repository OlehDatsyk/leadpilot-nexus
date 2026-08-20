"""
LeadPilot Nexus - AI Lead Management & Sales Automation Platform
Author: Oleh Datsyk

Application entry point. Exposes the FastAPI `app` object used by both:
    - local development:  uvicorn app:app --host 127.0.0.1 --port 8000 --reload
    - Render deployment:  uvicorn app:app --host 0.0.0.0 --port $PORT
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from config import settings
from database import SessionLocal, init_db
from logging_config import configure_logging, get_logger
from routes import ai, dashboard, interactions, leads, pages, tasks, workflows
from services.workflow_service import seed_default_workflows

configure_logging()
logger = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s (author: %s)", settings.app_name, settings.author)
    init_db()
    db = SessionLocal()
    try:
        seed_default_workflows(db)
    except Exception:  # noqa: BLE001
        logger.exception("Failed to seed default workflows")
    finally:
        db.close()

    from ai.router import ai_router

    configured = ai_router.configured_providers()
    if configured:
        logger.info("AI providers configured: %s", ", ".join(configured))
    else:
        logger.warning(
            "No AI providers configured. AI features will be unavailable until an "
            "API key is added to .env."
        )
    logger.info("%s startup complete.", settings.app_name)

    yield

    logger.info("Shutting down %s.", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    description="AI-powered lead management and sales automation platform with multi-provider AI support.",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="static"), name="static")

# API routers
app.include_router(leads.router)
app.include_router(ai.router)
app.include_router(workflows.router)
app.include_router(tasks.router)
app.include_router(interactions.router)
app.include_router(dashboard.router)

# HTML page routes (must be included last so /api/* isn't shadowed)
app.include_router(pages.router)


@app.get("/api/health", tags=["system"])
def health_check():
    return {"status": "healthy", "application": settings.app_name}
