"""
LeadPilot Nexus - Default workflow templates.

These two workflows are seeded automatically the first time the database
is initialized (see services/workflow_service.py: seed_default_workflows).
They demonstrate the automation engine end-to-end and match the example
flows described in the project spec.
"""
from __future__ import annotations

DEFAULT_WORKFLOWS = [
    {
        "name": "New Lead Processing",
        "description": (
            "Runs AI analysis and scoring on a new lead, classifies it, and "
            "generates outreach automatically when the score qualifies it "
            "as a high-value lead."
        ),
        "trigger_type": "lead_created",
        "enabled": True,
        "steps": [
            {"type": "trigger", "name": "lead_created", "params": {}},
            {"type": "ai_action", "name": "analyze_lead", "params": {}},
            {"type": "ai_action", "name": "score_lead", "params": {}},
            {"type": "ai_action", "name": "classify_lead", "params": {}},
            {
                "type": "condition",
                "name": "high_score_check",
                "params": {"field": "score", "operator": ">=", "value": 70},
            },
            {
                "type": "data_action",
                "name": "set_priority",
                "params": {"value": "High"},
            },
            {
                "type": "ai_action",
                "name": "generate_outreach",
                "params": {"channel": "Email", "tone": "Professional", "length": "Medium"},
            },
            {
                "type": "data_action",
                "name": "create_task",
                "params": {
                    "title": "Send outreach to high-value lead",
                    "description": "AI-generated outreach is ready for review and sending.",
                    "task_type": "Email",
                },
            },
            {"type": "data_action", "name": "save_result", "params": {}},
        ],
    },
    {
        "name": "Inactive Lead Re-engagement",
        "description": (
            "Detects leads that have gone quiet for more than 7 days, "
            "summarizes their history with AI, and generates a follow-up "
            "message plus a task to send it."
        ),
        "trigger_type": "inactive_lead",
        "enabled": True,
        "steps": [
            {"type": "trigger", "name": "lead_inactive", "params": {}},
            {
                "type": "condition",
                "name": "inactivity_check",
                "params": {"field": "inactive_days", "operator": ">", "value": 7},
            },
            {"type": "ai_action", "name": "analyze_lead", "params": {}},
            {"type": "ai_action", "name": "generate_followup", "params": {}},
            {
                "type": "data_action",
                "name": "create_task",
                "params": {
                    "title": "Re-engage inactive lead",
                    "description": "AI-generated follow-up is ready to send to this inactive lead.",
                    "task_type": "Follow-up",
                },
            },
            {"type": "data_action", "name": "save_result", "params": {}},
        ],
    },
]
