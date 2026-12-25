"""LeadPilot Nexus - lead CRUD and CSV import/export tests."""

SAMPLE_LEAD = {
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
    "notes": "Met at a trade show.",
}


def test_create_lead(client):
    response = client.post("/api/leads", json=SAMPLE_LEAD)
    assert response.status_code == 200
    body = response.json()
    assert body["first_name"] == "Jane"
    assert body["id"] > 0
    assert body["status"] == "New"


def test_list_leads(client):
    client.post("/api/leads", json=SAMPLE_LEAD)
    response = client.get("/api/leads")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert isinstance(body["items"], list)


def test_get_single_lead(client):
    created = client.post("/api/leads", json=SAMPLE_LEAD).json()
    response = client.get(f"/api/leads/{created['id']}")
    assert response.status_code == 200
    assert response.json()["email"] == "jane.doe@example.com"


def test_get_missing_lead_returns_404(client):
    response = client.get("/api/leads/999999")
    assert response.status_code == 404


def test_update_lead(client):
    created = client.post("/api/leads", json=SAMPLE_LEAD).json()
    response = client.put(f"/api/leads/{created['id']}", json={"status": "Contacted", "priority": "High"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "Contacted"
    assert body["priority"] == "High"


def test_delete_lead(client):
    created = client.post("/api/leads", json=SAMPLE_LEAD).json()
    response = client.delete(f"/api/leads/{created['id']}")
    assert response.status_code == 200
    assert client.get(f"/api/leads/{created['id']}").status_code == 404


def test_lead_requires_first_name(client):
    response = client.post("/api/leads", json={"first_name": ""})
    assert response.status_code == 422


def test_csv_export_returns_csv(client):
    client.post("/api/leads", json=SAMPLE_LEAD)
    response = client.get("/api/leads/export")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "first_name" in response.text


def test_csv_import_valid_rows(client):
    csv_content = (
        "first_name,last_name,email,company\n"
        "Alice,Smith,alice@example.com,Beta Inc\n"
        "Bob,Jones,bob@example.com,Gamma LLC\n"
    )
    files = {"file": ("leads.csv", csv_content, "text/csv")}
    response = client.post("/api/leads/import", files=files)
    assert response.status_code == 200
    body = response.json()
    assert body["imported"] == 2
    assert body["skipped"] == 0


def test_csv_import_skips_invalid_rows(client):
    csv_content = "first_name,company\n,Missing Name Co\nValidName,Has Name Co\n"
    files = {"file": ("leads.csv", csv_content, "text/csv")}
    response = client.post("/api/leads/import", files=files)
    assert response.status_code == 200
    body = response.json()
    assert body["imported"] == 1
    assert body["skipped"] == 1


def test_csv_import_skips_unparseable_row_and_continues(client):
    # A field over the csv module's 128 KiB limit makes the reader raise
    # csv.Error; that row is skipped and the rows after it still import.
    oversized = "x" * 200_000
    csv_content = f"first_name,notes\nAna,{oversized}\nBob,ok\nCid,ok\n"
    files = {"file": ("leads.csv", csv_content, "text/csv")}
    response = client.post("/api/leads/import", files=files)
    assert response.status_code == 200
    body = response.json()
    assert body["imported"] == 2
    assert body["skipped"] == 1
    assert body["errors"][0].startswith("Row 2: could not be parsed")


def test_csv_import_rejects_non_csv(client):
    files = {"file": ("leads.txt", "not a csv", "text/plain")}
    response = client.post("/api/leads/import", files=files)
    assert response.status_code == 400
