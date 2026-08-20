/* LeadPilot Nexus - shared frontend helpers */

const LP = (() => {
  async function api(path, options = {}) {
    const opts = Object.assign({ headers: {} }, options);
    if (opts.body && !(opts.body instanceof FormData)) {
      opts.headers["Content-Type"] = "application/json";
    }
    let response;
    try {
      response = await fetch(path, opts);
    } catch (err) {
      throw new Error("Network error: could not reach the server.");
    }
    let payload = null;
    const text = await response.text();
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch (err) {
        payload = text;
      }
    }
    if (!response.ok) {
      const detail =
        (payload && payload.detail) ||
        (typeof payload === "string" ? payload : null) ||
        `Request failed (${response.status})`;
      const err = new Error(detail);
      err.status = response.status;
      err.payload = payload;
      throw err;
    }
    return payload;
  }

  function showAlert(message, type = "info") {
    const el = document.getElementById("global-alert");
    if (!el) return;
    el.textContent = message;
    el.className = `alert alert-${type}`;
    el.classList.remove("hidden");
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (type !== "error") {
      setTimeout(() => el.classList.add("hidden"), 6000);
    }
  }

  function hideAlert() {
    const el = document.getElementById("global-alert");
    if (el) el.classList.add("hidden");
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function classificationBadge(cls) {
    const map = { Hot: "badge-hot", Warm: "badge-warm", Cold: "badge-cold" };
    return `<span class="badge ${map[cls] || "badge-neutral"}">${escapeHtml(cls || "Cold")}</span>`;
  }

  function statusBadge(status) {
    const positive = ["Won", "Qualified", "Engaged"];
    const negative = ["Lost", "Inactive"];
    let cls = "badge-neutral";
    if (positive.includes(status)) cls = "badge-success";
    if (negative.includes(status)) cls = "badge-danger";
    return `<span class="badge ${cls}">${escapeHtml(status || "New")}</span>`;
  }

  function priorityBadge(priority) {
    const map = { High: "badge-hot", Medium: "badge-warm", Low: "badge-cold" };
    return `<span class="badge ${map[priority] || "badge-neutral"}">${escapeHtml(priority || "Medium")}</span>`;
  }

  function formatDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return "-";
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

  function formatDateTime(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return "-";
    return d.toLocaleString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function debounce(fn, delay) {
    let timer = null;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), delay);
    };
  }

  return {
    api,
    showAlert,
    hideAlert,
    escapeHtml,
    classificationBadge,
    statusBadge,
    priorityBadge,
    formatDate,
    formatDateTime,
    debounce,
  };
})();
