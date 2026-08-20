"""LeadPilot Nexus - workflow engine and API tests."""


def test_default_workflows_are_seeded(client):
    response = client.get("/api/workflows")
    assert response.status_code == 200
    names = {w["name"] for w in response.json()}
    assert "New Lead Processing" in names
    assert "Inactive Lead Re-engagement" in names


def test_create_and_run_simple_workflow(client):
    lead = client.post("/api/leads", json={"first_name": "Workflow", "last_name": "Test", "company": "Test Co"}).json()

    workflow_payload = {
        "name": "Set High Priority",
        "description": "Simple test workflow with only data actions (no AI keys needed).",
        "trigger_type": "manual",
        "enabled": True,
        "steps": [
            {"type": "trigger", "name": "manual", "params": {}},
            {"type": "data_action", "name": "set_priority", "params": {"value": "High"}},
            {"type": "data_action", "name": "create_task", "params": {"title": "Follow up now"}},
            {"type": "data_action", "name": "save_result", "params": {}},
        ],
    }
    created = client.post("/api/workflows", json=workflow_payload).json()
    assert created["id"] > 0

    run_response = client.post(f"/api/workflows/{created['id']}/run", json={"lead_id": lead["id"]})
    assert run_response.status_code == 200
    run = run_response.json()
    assert run["status"] == "Completed"

    updated_lead = client.get(f"/api/leads/{lead['id']}").json()
    assert updated_lead["priority"] == "High"

    tasks = client.get(f"/api/leads/{lead['id']}/tasks").json()
    assert any(t["title"] == "Follow up now" for t in tasks)


def test_workflow_condition_stops_execution(client):
    lead = client.post("/api/leads", json={"first_name": "LowScore", "company": "Test Co"}).json()

    workflow_payload = {
        "name": "High Score Only",
        "description": "Should stop before setting priority because score is too low.",
        "trigger_type": "manual",
        "enabled": True,
        "steps": [
            {"type": "condition", "name": "score_check", "params": {"field": "score", "operator": ">=", "value": 999}},
            {"type": "data_action", "name": "set_priority", "params": {"value": "High"}},
        ],
    }
    created = client.post("/api/workflows", json=workflow_payload).json()
    run_response = client.post(f"/api/workflows/{created['id']}/run", json={"lead_id": lead["id"]})
    run = run_response.json()
    assert run["result"]["stopped_on_condition"] is True

    updated_lead = client.get(f"/api/leads/{lead['id']}").json()
    assert updated_lead["priority"] != "High"


def test_workflow_toggle_and_delete(client):
    created = client.post("/api/workflows", json={
        "name": "Temp Workflow", "description": "", "trigger_type": "manual", "enabled": True, "steps": [],
    }).json()

    disabled = client.put(f"/api/workflows/{created['id']}", json={"enabled": False}).json()
    assert disabled["enabled"] is False

    delete_response = client.delete(f"/api/workflows/{created['id']}")
    assert delete_response.status_code == 200
    assert client.get(f"/api/workflows/{created['id']}").status_code == 404


def test_workflow_run_with_no_lead_and_no_steps_does_not_crash(client):
    created = client.post("/api/workflows", json={
        "name": "Empty Workflow", "description": "", "trigger_type": "manual", "enabled": True, "steps": [],
    }).json()
    run_response = client.post(f"/api/workflows/{created['id']}/run", json={})
    assert run_response.status_code == 200
    assert run_response.json()["status"] == "Failed"
