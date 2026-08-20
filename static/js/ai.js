/* LeadPilot Nexus - AI Analysis workspace logic */

let allLeads = [];
let selectedLeadId = null;
let selectedAction = "full_analysis";
let selectedProvider = "auto";

const ACTION_ENDPOINTS = {
  full_analysis: "analyse",
  score: "score",
  outreach: "outreach",
  followup: "followup",
  summary: "summary",
  next_action: "next-action",
};

async function loadLeadsForSelect() {
  try {
    const data = await LP.api("/api/leads?page_size=200");
    allLeads = data.items;
    renderLeadOptions(allLeads);

    // Pre-select lead if lead_id is in the query string (linked from Leads page)
    const params = new URLSearchParams(window.location.search);
    const preselect = params.get("lead_id");
    if (preselect) {
      selectedLeadId = parseInt(preselect, 10);
      const select = document.getElementById("lead-select");
      select.value = String(selectedLeadId);
    }
  } catch (err) {
    document.getElementById("ai-status").textContent = "Could not load leads: " + err.message;
  }
}

function renderLeadOptions(items) {
  const select = document.getElementById("lead-select");
  if (!items.length) {
    select.innerHTML = '<option disabled>No leads found. Add a lead first.</option>';
    return;
  }
  select.innerHTML = items.map(l =>
    `<option value="${l.id}">${LP.escapeHtml(l.full_name || l.first_name)} - ${LP.escapeHtml(l.company || "No company")}</option>`
  ).join("");
}

document.getElementById("lead-select").addEventListener("change", (e) => {
  selectedLeadId = parseInt(e.target.value, 10);
});

document.getElementById("lead-search").addEventListener("input", LP.debounce((e) => {
  const q = e.target.value.toLowerCase();
  const filtered = allLeads.filter(l =>
    (l.full_name || "").toLowerCase().includes(q) ||
    (l.company || "").toLowerCase().includes(q) ||
    (l.email || "").toLowerCase().includes(q)
  );
  renderLeadOptions(filtered);
}, 250));

document.querySelectorAll("#action-pills .pill").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#action-pills .pill").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedAction = btn.dataset.action;
    document.getElementById("outreach-options").style.display =
      selectedAction === "outreach" || selectedAction === "followup" ? "block" : "none";
  });
});

document.querySelectorAll("#provider-pills .pill").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#provider-pills .pill").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedProvider = btn.dataset.provider;
  });
});

function renderResult(analysisType, result) {
  const statusEl = document.getElementById("ai-status");
  const resultEl = document.getElementById("ai-result");

  if (!result.success) {
    statusEl.innerHTML = `<span class="badge badge-danger">Failed</span>`;
    resultEl.innerHTML = `<div class="alert alert-error">${LP.escapeHtml(result.error || "AI request failed.")}</div>
      ${renderAttempts(result.attempts)}`;
    return;
  }

  statusEl.innerHTML = `<span class="badge badge-success">Success</span> &nbsp; AI Provider Used: <strong>${LP.escapeHtml(result.provider_used)}</strong>`;

  const d = result.result;
  let body;
  if (d && d.message) {
    body = (d.subject ? `Subject: ${d.subject}\n\n` : "") + d.message;
  } else {
    body = JSON.stringify(d, null, 2);
  }
  resultEl.innerHTML = `<div class="result-box">${LP.escapeHtml(body)}</div>${renderAttempts(result.attempts)}`;
}

function renderAttempts(attempts) {
  if (!attempts || !attempts.length) return "";
  const rows = attempts.map(a => `<tr>
    <td>${LP.escapeHtml(a.provider)}</td>
    <td><span class="badge ${a.status === "success" ? "badge-success" : a.status === "skipped" ? "badge-neutral" : "badge-danger"}">${LP.escapeHtml(a.status)}</span></td>
    <td>${LP.escapeHtml(a.reason || "")}</td>
  </tr>`).join("");
  return `<div class="mt-16"><div class="text-dim text-sm mb-8">Provider attempt log:</div>
    <div class="table-wrap"><table><thead><tr><th>Provider</th><th>Status</th><th>Detail</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

document.getElementById("btn-run-ai").addEventListener("click", async () => {
  if (!selectedLeadId) {
    LP.showAlert("Please select a lead first.", "error");
    return;
  }
  const endpoint = ACTION_ENDPOINTS[selectedAction];
  const payload = {
    provider: selectedProvider,
    channel: document.getElementById("opt-channel") ? document.getElementById("opt-channel").value : "Email",
    tone: document.getElementById("opt-tone") ? document.getElementById("opt-tone").value : "Professional",
    length: document.getElementById("opt-length") ? document.getElementById("opt-length").value : "Medium",
  };

  document.getElementById("ai-status").innerHTML = '<span class="spinner"></span> Processing with AI (this may take a few seconds)...';
  document.getElementById("ai-result").innerHTML = "";

  try {
    const result = await LP.api(`/api/leads/${selectedLeadId}/${endpoint}`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    renderResult(selectedAction, result);
  } catch (err) {
    document.getElementById("ai-status").innerHTML = `<span class="badge badge-danger">Error</span>`;
    document.getElementById("ai-result").innerHTML = `<div class="alert alert-error">${LP.escapeHtml(err.message)}</div>`;
  }
});

loadLeadsForSelect();
