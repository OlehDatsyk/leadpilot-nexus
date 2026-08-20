/* LeadPilot Nexus - Workflow builder & dashboard logic */

const AI_ACTION_NAMES = [
  ["analyze_lead", "Analyse Lead"],
  ["score_lead", "Score Lead"],
  ["classify_lead", "Classify Lead"],
  ["generate_outreach", "Generate Outreach"],
  ["generate_followup", "Generate Follow-up"],
];
const DATA_ACTION_NAMES = [
  ["set_priority", "Set Priority"],
  ["set_status", "Set Status"],
  ["create_task", "Create Task"],
  ["save_result", "Save Result"],
];
const CONDITION_FIELDS = ["score", "status", "priority", "classification", "inactive_days", "source"];
const OPERATORS = ["==", "!=", ">", ">=", "<", "<=", "contains"];

let workflowSteps = [];

async function loadWorkflows() {
  const tbody = document.getElementById("workflows-tbody");
  try {
    const workflows = await LP.api("/api/workflows");
    if (!workflows.length) {
      tbody.innerHTML = '<tr><td colspan="7"><div class="empty-state">No workflows yet. Create one to get started.</div></td></tr>';
    } else {
      tbody.innerHTML = workflows.map(w => `
        <tr>
          <td>${LP.escapeHtml(w.name)}</td>
          <td><span class="badge badge-neutral">${LP.escapeHtml(w.trigger_type)}</span></td>
          <td><span class="badge ${w.enabled ? "badge-success" : "badge-neutral"}">${w.enabled ? "Enabled" : "Disabled"}</span></td>
          <td>${LP.formatDateTime(w.last_run_at)}</td>
          <td>${w.run_count}</td>
          <td>${w.success_rate}%</td>
          <td>
            <div class="flex-gap">
              <button class="btn btn-ghost btn-sm" onclick="openRunModal(${w.id})">Run Now</button>
              <button class="btn btn-ghost btn-sm" onclick="editWorkflow(${w.id})">Edit</button>
              <button class="btn btn-ghost btn-sm" onclick="toggleWorkflow(${w.id}, ${!w.enabled})">${w.enabled ? "Disable" : "Enable"}</button>
              <button class="btn btn-danger btn-sm" onclick="deleteWorkflow(${w.id})">Delete</button>
            </div>
          </td>
        </tr>`).join("");
    }
    renderRunsLog(workflows);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7"><div class="empty-state">Could not load workflows: ${LP.escapeHtml(err.message)}</div></td></tr>`;
  }
}

async function renderRunsLog(workflows) {
  const el = document.getElementById("runs-log");
  let allRuns = [];
  for (const w of workflows) {
    try {
      const runs = await LP.api(`/api/workflows/${w.id}/runs`);
      runs.forEach(r => allRuns.push(Object.assign({ workflow_name: w.name }, r)));
    } catch (err) { /* ignore */ }
  }
  allRuns.sort((a, b) => new Date(b.started_at) - new Date(a.started_at));
  allRuns = allRuns.slice(0, 25);
  if (!allRuns.length) {
    el.innerHTML = '<div class="empty-state">No workflow runs yet. Click "Run Now" on a workflow to execute it.</div>';
    return;
  }
  el.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Workflow</th><th>Lead</th><th>Status</th><th>Started</th><th>Completed</th></tr></thead><tbody>
    ${allRuns.map(r => `<tr>
      <td>${LP.escapeHtml(r.workflow_name)}</td>
      <td>${r.lead_id ? `<a href="/leads/${r.lead_id}">Lead #${r.lead_id}</a>` : "-"}</td>
      <td><span class="badge ${r.status === "Completed" ? "badge-success" : r.status === "Failed" ? "badge-danger" : "badge-neutral"}">${LP.escapeHtml(r.status)}</span></td>
      <td>${LP.formatDateTime(r.started_at)}</td>
      <td>${LP.formatDateTime(r.completed_at)}</td>
    </tr>`).join("")}
  </tbody></table></div>`;
}

/* ---------------- Builder ---------------- */
function stepParamFields(type, index, params) {
  params = params || {};
  if (type === "trigger") {
    return `<div class="field"><label>Trigger Name</label>
      <select onchange="updateStepField(${index}, 'name', this.value)">
        <option value="lead_created" ${params._name === "lead_created" ? "selected" : ""}>Lead Created</option>
        <option value="lead_inactive" ${params._name === "lead_inactive" ? "selected" : ""}>Lead Inactive</option>
      </select></div>`;
  }
  if (type === "condition") {
    return `<div class="form-row">
      <div class="field"><label>Field</label>
        <select onchange="updateStepParam(${index}, 'field', this.value)">
          ${CONDITION_FIELDS.map(f => `<option value="${f}" ${params.field === f ? "selected" : ""}>${f}</option>`).join("")}
        </select></div>
      <div class="field"><label>Operator</label>
        <select onchange="updateStepParam(${index}, 'operator', this.value)">
          ${OPERATORS.map(o => `<option value="${o}" ${params.operator === o ? "selected" : ""}>${o}</option>`).join("")}
        </select></div>
      <div class="field"><label>Value</label>
        <input type="text" value="${LP.escapeHtml(params.value ?? "")}" onchange="updateStepParam(${index}, 'value', this.value)" /></div>
    </div>`;
  }
  if (type === "ai_action") {
    return `<div class="field"><label>AI Action</label>
      <select onchange="updateStepField(${index}, 'name', this.value)">
        ${AI_ACTION_NAMES.map(([v, l]) => `<option value="${v}" ${params._name === v ? "selected" : ""}>${l}</option>`).join("")}
      </select></div>`;
  }
  if (type === "data_action") {
    return `<div class="field"><label>Data Action</label>
      <select onchange="updateStepField(${index}, 'name', this.value)">
        ${DATA_ACTION_NAMES.map(([v, l]) => `<option value="${v}" ${params._name === v ? "selected" : ""}>${l}</option>`).join("")}
      </select></div>
      <div class="field"><label>Value / Title (optional)</label>
        <input type="text" value="${LP.escapeHtml(params.value || params.title || "")}"
          onchange="updateStepParam(${index}, ${type === 'data_action' ? "'value'" : "'value'"}, this.value); updateStepParam(${index}, 'title', this.value)" /></div>`;
  }
  return "";
}

function renderSteps() {
  const container = document.getElementById("steps-container");
  if (!workflowSteps.length) {
    container.innerHTML = '<div class="text-faint text-sm">No steps yet. Add a trigger, condition, or action below.</div>';
    return;
  }
  container.innerHTML = workflowSteps.map((step, i) => `
    <div class="workflow-step">
      <div class="flex-between mb-8">
        <span class="badge badge-neutral">${i + 1}. ${step.type.replace("_", " ").toUpperCase()}</span>
        <button type="button" class="btn btn-ghost btn-sm" onclick="removeStep(${i})">Remove</button>
      </div>
      ${stepParamFields(step.type, i, Object.assign({}, step.params, { _name: step.name }))}
    </div>
  `).join("");
}

function addStep(type) {
  const defaults = {
    trigger: { name: "lead_created", params: {} },
    condition: { name: "condition_check", params: { field: "score", operator: ">=", value: "70" } },
    ai_action: { name: "analyze_lead", params: {} },
    data_action: { name: "save_result", params: {} },
  };
  workflowSteps.push(Object.assign({ type }, defaults[type]));
  renderSteps();
}
function removeStep(index) {
  workflowSteps.splice(index, 1);
  renderSteps();
}
function updateStepField(index, field, value) {
  workflowSteps[index][field] = value;
}
function updateStepParam(index, key, value) {
  workflowSteps[index].params = workflowSteps[index].params || {};
  workflowSteps[index].params[key] = value;
}

/* ---------------- Modal open/close ---------------- */
const workflowModal = document.getElementById("workflow-modal");
document.getElementById("btn-new-workflow").addEventListener("click", () => {
  document.getElementById("workflow-modal-title").textContent = "Create Workflow";
  document.getElementById("w-id").value = "";
  document.getElementById("w-name").value = "";
  document.getElementById("w-description").value = "";
  document.getElementById("w-trigger").value = "manual";
  workflowSteps = [];
  renderSteps();
  workflowModal.classList.remove("hidden");
});
document.getElementById("workflow-modal-close").addEventListener("click", () => workflowModal.classList.add("hidden"));
document.getElementById("workflow-cancel-btn").addEventListener("click", () => workflowModal.classList.add("hidden"));

async function editWorkflow(id) {
  try {
    const w = await LP.api(`/api/workflows/${id}`);
    document.getElementById("workflow-modal-title").textContent = "Edit Workflow";
    document.getElementById("w-id").value = w.id;
    document.getElementById("w-name").value = w.name;
    document.getElementById("w-description").value = w.description;
    document.getElementById("w-trigger").value = w.trigger_type;
    workflowSteps = w.steps.map(s => ({ type: s.type, name: s.name, params: s.params || {} }));
    renderSteps();
    workflowModal.classList.remove("hidden");
  } catch (err) {
    LP.showAlert("Could not load workflow: " + err.message, "error");
  }
}

document.getElementById("workflow-save-btn").addEventListener("click", async () => {
  const id = document.getElementById("w-id").value;
  const payload = {
    name: document.getElementById("w-name").value.trim(),
    description: document.getElementById("w-description").value.trim(),
    trigger_type: document.getElementById("w-trigger").value,
    enabled: true,
    steps: workflowSteps.map(s => ({ type: s.type, name: s.name, params: s.params || {} })),
  };
  if (!payload.name) { LP.showAlert("Workflow name is required.", "error"); return; }
  try {
    if (id) {
      await LP.api(`/api/workflows/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      LP.showAlert("Workflow updated.", "success");
    } else {
      await LP.api("/api/workflows", { method: "POST", body: JSON.stringify(payload) });
      LP.showAlert("Workflow created.", "success");
    }
    workflowModal.classList.add("hidden");
    loadWorkflows();
  } catch (err) {
    LP.showAlert("Could not save workflow: " + err.message, "error");
  }
});

async function toggleWorkflow(id, enabled) {
  try {
    await LP.api(`/api/workflows/${id}`, { method: "PUT", body: JSON.stringify({ enabled }) });
    loadWorkflows();
  } catch (err) { LP.showAlert("Could not update workflow: " + err.message, "error"); }
}

async function deleteWorkflow(id) {
  if (!confirm("Delete this workflow?")) return;
  try {
    await LP.api(`/api/workflows/${id}`, { method: "DELETE" });
    LP.showAlert("Workflow deleted.", "success");
    loadWorkflows();
  } catch (err) { LP.showAlert("Could not delete workflow: " + err.message, "error"); }
}

/* ---------------- Run Now ---------------- */
const runModal = document.getElementById("run-modal");
async function openRunModal(id) {
  document.getElementById("run-workflow-id").value = id;
  document.getElementById("run-result").innerHTML = "";
  const select = document.getElementById("run-lead-select");
  try {
    const data = await LP.api("/api/leads?page_size=200");
    select.innerHTML = '<option value="">- No specific lead -</option>' +
      data.items.map(l => `<option value="${l.id}">${LP.escapeHtml(l.full_name)} - ${LP.escapeHtml(l.company || "")}</option>`).join("");
  } catch (err) { /* ignore */ }
  runModal.classList.remove("hidden");
}
document.getElementById("run-modal-close").addEventListener("click", () => runModal.classList.add("hidden"));
document.getElementById("run-cancel-btn").addEventListener("click", () => runModal.classList.add("hidden"));

document.getElementById("run-submit-btn").addEventListener("click", async () => {
  const id = document.getElementById("run-workflow-id").value;
  const leadId = document.getElementById("run-lead-select").value;
  document.getElementById("run-result").innerHTML = '<div class="loading"><span class="spinner"></span> Running workflow...</div>';
  try {
    const run = await LP.api(`/api/workflows/${id}/run`, {
      method: "POST",
      body: JSON.stringify({ lead_id: leadId ? parseInt(leadId, 10) : null }),
    });
    document.getElementById("run-result").innerHTML = `
      <div class="alert ${run.status === "Completed" ? "alert-success" : "alert-error"}">Run status: ${run.status}</div>
      <div class="result-box">${LP.escapeHtml(JSON.stringify(run.result, null, 2))}</div>
    `;
    loadWorkflows();
  } catch (err) {
    document.getElementById("run-result").innerHTML = `<div class="alert alert-error">${LP.escapeHtml(err.message)}</div>`;
  }
});

loadWorkflows();
