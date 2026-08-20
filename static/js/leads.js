/* LeadPilot Nexus - Leads page logic */

let currentPage = 1;
const pageSize = 25;
let lastTotal = 0;

function currentFilters() {
  return {
    search: document.getElementById("search-input").value.trim(),
    status: document.getElementById("filter-status").value,
    priority: document.getElementById("filter-priority").value,
    classification: document.getElementById("filter-classification").value,
  };
}

async function loadLeads() {
  const tbody = document.getElementById("leads-tbody");
  tbody.innerHTML = '<tr><td colspan="9" class="loading"><span class="spinner"></span> Loading leads...</td></tr>';
  const f = currentFilters();
  const params = new URLSearchParams({
    page: currentPage,
    page_size: pageSize,
    search: f.search,
    status: f.status,
    priority: f.priority,
    classification: f.classification,
  });
  try {
    const data = await LP.api("/api/leads?" + params.toString());
    lastTotal = data.total;
    renderLeads(data.items);
    renderPagination(data.total);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9"><div class="empty-state">Could not load leads: ${LP.escapeHtml(err.message)}</div></td></tr>`;
  }
}

function renderLeads(items) {
  const tbody = document.getElementById("leads-tbody");
  if (!items.length) {
    tbody.innerHTML = '<tr><td colspan="9"><div class="empty-state"><div class="empty-state-icon">&#9776;</div>No leads found. Try adjusting your filters or add a new lead.</div></td></tr>';
    return;
  }
  tbody.innerHTML = items.map(l => `
    <tr>
      <td><a href="/leads/${l.id}">${LP.escapeHtml(l.full_name || l.first_name)}</a></td>
      <td>${LP.escapeHtml(l.company)}</td>
      <td>${LP.escapeHtml(l.job_title)}</td>
      <td>${LP.statusBadge(l.status)}</td>
      <td>${LP.priorityBadge(l.priority)}</td>
      <td>${l.score} ${LP.classificationBadge(l.classification)}</td>
      <td>${LP.escapeHtml(l.source)}</td>
      <td>${LP.formatDate(l.last_contacted_at)}</td>
      <td>
        <div class="flex-gap">
          <a class="btn btn-ghost btn-sm" href="/leads/${l.id}">View</a>
          <button class="btn btn-ghost btn-sm" onclick="editLead(${l.id})">Edit</button>
          <button class="btn btn-ghost btn-sm" onclick="window.location.href='/ai?lead_id=${l.id}'">Analyse</button>
          <button class="btn btn-danger btn-sm" onclick="deleteLead(${l.id})">Delete</button>
        </div>
      </td>
    </tr>
  `).join("");
}

function renderPagination(total) {
  const totalPages = Math.max(Math.ceil(total / pageSize), 1);
  document.getElementById("page-info").textContent = `Page ${currentPage} of ${totalPages} (${total} leads)`;
  document.getElementById("btn-prev-page").disabled = currentPage <= 1;
  document.getElementById("btn-next-page").disabled = currentPage >= totalPages;
}

document.getElementById("btn-prev-page").addEventListener("click", () => {
  if (currentPage > 1) { currentPage--; loadLeads(); }
});
document.getElementById("btn-next-page").addEventListener("click", () => {
  const totalPages = Math.max(Math.ceil(lastTotal / pageSize), 1);
  if (currentPage < totalPages) { currentPage++; loadLeads(); }
});

const debouncedReload = LP.debounce(() => { currentPage = 1; loadLeads(); }, 350);
document.getElementById("search-input").addEventListener("input", debouncedReload);
["filter-status", "filter-priority", "filter-classification"].forEach(id => {
  document.getElementById(id).addEventListener("change", () => { currentPage = 1; loadLeads(); });
});

/* ---------------- Add / Edit modal ---------------- */
const leadModal = document.getElementById("lead-modal");
const leadForm = document.getElementById("lead-form");

function openLeadModal() {
  leadModal.classList.remove("hidden");
}
function closeLeadModal() {
  leadModal.classList.add("hidden");
  leadForm.reset();
  document.getElementById("lead-id").value = "";
}

document.getElementById("btn-add-lead").addEventListener("click", () => {
  document.getElementById("lead-modal-title").textContent = "Add Lead";
  leadForm.reset();
  document.getElementById("lead-id").value = "";
  openLeadModal();
});
document.getElementById("lead-modal-close").addEventListener("click", closeLeadModal);
document.getElementById("lead-cancel-btn").addEventListener("click", closeLeadModal);

async function editLead(id) {
  try {
    const lead = await LP.api(`/api/leads/${id}`);
    document.getElementById("lead-modal-title").textContent = "Edit Lead";
    document.getElementById("lead-id").value = lead.id;
    document.getElementById("f-first-name").value = lead.first_name || "";
    document.getElementById("f-last-name").value = lead.last_name || "";
    document.getElementById("f-email").value = lead.email || "";
    document.getElementById("f-phone").value = lead.phone || "";
    document.getElementById("f-job-title").value = lead.job_title || "";
    document.getElementById("f-company").value = lead.company || "";
    document.getElementById("f-industry").value = lead.industry || "";
    document.getElementById("f-company-size").value = lead.company_size || "";
    document.getElementById("f-location").value = lead.location || "";
    document.getElementById("f-website").value = lead.website || "";
    document.getElementById("f-source").value = lead.source || "";
    document.getElementById("f-status").value = lead.status || "New";
    document.getElementById("f-priority").value = lead.priority || "Medium";
    document.getElementById("f-tags").value = lead.tags || "";
    document.getElementById("f-notes").value = lead.notes || "";
    openLeadModal();
  } catch (err) {
    LP.showAlert("Could not load lead: " + err.message, "error");
  }
}

leadForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = document.getElementById("lead-id").value;
  const payload = {
    first_name: document.getElementById("f-first-name").value.trim(),
    last_name: document.getElementById("f-last-name").value.trim(),
    email: document.getElementById("f-email").value.trim(),
    phone: document.getElementById("f-phone").value.trim(),
    job_title: document.getElementById("f-job-title").value.trim(),
    company: document.getElementById("f-company").value.trim(),
    industry: document.getElementById("f-industry").value.trim(),
    company_size: document.getElementById("f-company-size").value.trim(),
    location: document.getElementById("f-location").value.trim(),
    website: document.getElementById("f-website").value.trim(),
    source: document.getElementById("f-source").value.trim() || "Manual",
    status: document.getElementById("f-status").value,
    priority: document.getElementById("f-priority").value,
    tags: document.getElementById("f-tags").value.trim(),
    notes: document.getElementById("f-notes").value.trim(),
  };
  try {
    if (id) {
      await LP.api(`/api/leads/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      LP.showAlert("Lead updated successfully.", "success");
    } else {
      await LP.api("/api/leads", { method: "POST", body: JSON.stringify(payload) });
      LP.showAlert("Lead created successfully.", "success");
    }
    closeLeadModal();
    loadLeads();
  } catch (err) {
    LP.showAlert("Could not save lead: " + err.message, "error");
  }
});

async function deleteLead(id) {
  if (!confirm("Delete this lead? This cannot be undone.")) return;
  try {
    await LP.api(`/api/leads/${id}`, { method: "DELETE" });
    LP.showAlert("Lead deleted.", "success");
    loadLeads();
  } catch (err) {
    LP.showAlert("Could not delete lead: " + err.message, "error");
  }
}

/* ---------------- Export ---------------- */
document.getElementById("btn-export").addEventListener("click", () => {
  window.location.href = "/api/leads/export";
});

/* ---------------- Import ---------------- */
const importModal = document.getElementById("import-modal");
document.getElementById("btn-import").addEventListener("click", () => {
  document.getElementById("import-result").innerHTML = "";
  document.getElementById("csv-file-input").value = "";
  importModal.classList.remove("hidden");
});
document.getElementById("import-modal-close").addEventListener("click", () => importModal.classList.add("hidden"));
document.getElementById("import-cancel-btn").addEventListener("click", () => importModal.classList.add("hidden"));

document.getElementById("import-submit-btn").addEventListener("click", async () => {
  const fileInput = document.getElementById("csv-file-input");
  if (!fileInput.files.length) {
    LP.showAlert("Please choose a CSV file first.", "error");
    return;
  }
  const formData = new FormData();
  formData.append("file", fileInput.files[0]);
  document.getElementById("import-result").innerHTML = '<div class="loading"><span class="spinner"></span> Importing...</div>';
  try {
    const result = await LP.api("/api/leads/import", { method: "POST", body: formData });
    document.getElementById("import-result").innerHTML = `
      <div class="alert alert-success">Imported: ${result.imported} &nbsp;|&nbsp; Skipped: ${result.skipped} &nbsp;|&nbsp; Errors: ${result.errors.length}</div>
      ${result.errors.length ? `<div class="result-box mt-8">${result.errors.map(LP.escapeHtml).join("\n")}</div>` : ""}
    `;
    loadLeads();
  } catch (err) {
    document.getElementById("import-result").innerHTML = `<div class="alert alert-error">Import failed: ${LP.escapeHtml(err.message)}</div>`;
  }
});

/* ---------------- init ---------------- */
loadLeads();
