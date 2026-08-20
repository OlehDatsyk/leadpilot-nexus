"""
LeadPilot Nexus - Centralized AI prompts.

Every AI feature builds its prompt here rather than embedding prompt text
inline in routes/services. Each function returns a (system_prompt,
user_prompt) tuple. All prompts ask the model to reply with a single
JSON object so that AIProvider._parse_json() can reliably validate output.
"""
from __future__ import annotations

from typing import Any

BASE_SYSTEM = (
    "You are an expert B2B sales development assistant working inside "
    "LeadPilot Nexus, an AI sales automation platform. You analyse leads "
    "and craft outreach copy. Always respond with ONLY a single valid JSON "
    "object, no markdown, no commentary, matching exactly the schema the "
    "user message describes."
)


def _lead_profile_block(lead: dict[str, Any]) -> str:
    lines = [
        f"Name: {lead.get('full_name') or (lead.get('first_name', '') + ' ' + lead.get('last_name', '')).strip()}",
        f"Job Title: {lead.get('job_title') or 'Unknown'}",
        f"Company: {lead.get('company') or 'Unknown'}",
        f"Industry: {lead.get('industry') or 'Unknown'}",
        f"Company Size: {lead.get('company_size') or 'Unknown'}",
        f"Location: {lead.get('location') or 'Unknown'}",
        f"Website: {lead.get('website') or 'Unknown'}",
        f"Lead Source: {lead.get('source') or 'Unknown'}",
        f"Current Status: {lead.get('status') or 'New'}",
        f"Current Priority: {lead.get('priority') or 'Medium'}",
        f"Tags: {lead.get('tags') or 'None'}",
        f"Notes: {lead.get('notes') or 'None'}",
    ]
    return "\n".join(lines)


def _interactions_block(interactions: list[dict[str, Any]]) -> str:
    if not interactions:
        return "No interactions recorded yet."
    lines = []
    for i in interactions[:15]:
        lines.append(f"- [{i.get('created_at')}] {i.get('interaction_type')}: {i.get('content')}")
    return "\n".join(lines)


def lead_analysis_prompt(lead: dict[str, Any], interactions: list[dict[str, Any]]) -> tuple[str, str]:
    schema = (
        '{"summary": "string", "customer_profile": "string", '
        '"pain_points": ["string"], "buying_signals": ["string"], '
        '"risk_factors": ["string"], "recommended_approach": "string", '
        '"recommended_next_action": "string"}'
    )
    user = (
        "Analyse the following sales lead and return a JSON object matching "
        f"this schema exactly: {schema}\n\n"
        f"LEAD PROFILE:\n{_lead_profile_block(lead)}\n\n"
        f"INTERACTION HISTORY:\n{_interactions_block(interactions)}"
    )
    return BASE_SYSTEM, user


def lead_scoring_prompt(lead: dict[str, Any], interactions: list[dict[str, Any]]) -> tuple[str, str]:
    schema = (
        '{"score": 0, "classification": "Cold|Warm|Hot", "reasoning": "string", '
        '"recommended_action": "string"}'
    )
    user = (
        "Score this sales lead from 0-100 based on company fit, job role "
        "seniority, industry, engagement level, interaction history, lead "
        "source quality, notes and any buying signals. Classification "
        "bands: 0-39 Cold, 40-69 Warm, 70-100 Hot. Return JSON matching "
        f"exactly this schema: {schema}\n\n"
        f"LEAD PROFILE:\n{_lead_profile_block(lead)}\n\n"
        f"INTERACTION HISTORY:\n{_interactions_block(interactions)}"
    )
    return BASE_SYSTEM, user


def outreach_prompt(
    lead: dict[str, Any],
    channel: str,
    tone: str,
    length: str,
) -> tuple[str, str]:
    schema = '{"subject": "string or empty", "message": "string"}'
    user = (
        f"Write a personalized {channel} for this lead. Tone: {tone}. "
        f"Length: {length}. If the channel is Email or Sales introduction, "
        "include a short compelling subject line; otherwise leave subject "
        f"empty. Return JSON matching exactly this schema: {schema}\n\n"
        f"LEAD PROFILE:\n{_lead_profile_block(lead)}"
    )
    return BASE_SYSTEM, user


def followup_prompt(
    lead: dict[str, Any],
    previous_message: str,
    previous_response: str,
    days_since_contact: int,
    tone: str,
    length: str,
) -> tuple[str, str]:
    schema = '{"subject": "string or empty", "message": "string"}'
    user = (
        f"Write a follow-up message for this lead. It has been "
        f"{days_since_contact} day(s) since the last interaction. Tone: "
        f"{tone}. Length: {length}. "
        f"Previous message sent: {previous_message or 'None recorded'}\n"
        f"Lead's previous response: {previous_response or 'No response yet'}\n"
        f"Return JSON matching exactly this schema: {schema}\n\n"
        f"LEAD PROFILE:\n{_lead_profile_block(lead)}"
    )
    return BASE_SYSTEM, user


def summary_prompt(lead: dict[str, Any], interactions: list[dict[str, Any]]) -> tuple[str, str]:
    schema = '{"summary": "string", "key_points": ["string"]}'
    user = (
        "Summarize the entire history of this lead concisely for a sales "
        f"rep about to contact them. Return JSON matching exactly this "
        f"schema: {schema}\n\n"
        f"LEAD PROFILE:\n{_lead_profile_block(lead)}\n\n"
        f"INTERACTION HISTORY:\n{_interactions_block(interactions)}"
    )
    return BASE_SYSTEM, user


NEXT_ACTIONS = [
    "Contact now",
    "Send email",
    "Follow up later",
    "Research company",
    "Change priority",
    "Mark as qualified",
    "Mark as inactive",
    "Schedule follow-up",
]


def next_action_prompt(lead: dict[str, Any], interactions: list[dict[str, Any]]) -> tuple[str, str]:
    schema = '{"action": "string", "reasoning": "string"}'
    actions_list = ", ".join(NEXT_ACTIONS)
    user = (
        f"Recommend the single best next action for this lead, choosing "
        f"ONLY from this exact list: {actions_list}. Explain why briefly. "
        f"Return JSON matching exactly this schema: {schema}\n\n"
        f"LEAD PROFILE:\n{_lead_profile_block(lead)}\n\n"
        f"INTERACTION HISTORY:\n{_interactions_block(interactions)}"
    )
    return BASE_SYSTEM, user


CLASSIFICATION_STAGES = [
    "New",
    "Contacted",
    "Engaged",
    "Qualified",
    "Proposal",
    "Won",
    "Lost",
    "Inactive",
]


def classification_prompt(lead: dict[str, Any], interactions: list[dict[str, Any]]) -> tuple[str, str]:
    schema = '{"stage": "string", "reasoning": "string"}'
    stages_list = ", ".join(CLASSIFICATION_STAGES)
    user = (
        f"Classify this lead's sales pipeline stage, choosing ONLY from "
        f"this exact list: {stages_list}. Return JSON matching exactly "
        f"this schema: {schema}\n\n"
        f"LEAD PROFILE:\n{_lead_profile_block(lead)}\n\n"
        f"INTERACTION HISTORY:\n{_interactions_block(interactions)}"
    )
    return BASE_SYSTEM, user
