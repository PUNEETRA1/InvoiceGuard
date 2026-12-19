/**
 * Read-only audit logs viewer (audit-logs.html).
 */
(function () {
  let currentPage = 1;

  async function initAuditPage() {
    const user = window.IG_AUTH.requireAuth(["admin"]);
    if (!user) return;

    window.IG_UI.renderAppShell({
      activePage: "audit-logs",
      title: "Audit Logs",
      subtitle: "Immutable trail of authentication, verification, duplicate attempts, and approvals",
    });

    document.getElementById("auditFilterForm")?.addEventListener("submit", (e) => {
      e.preventDefault();
      currentPage = 1;
      fetchLogs();
    });
    document.getElementById("resetAuditFiltersBtn")?.addEventListener("click", () => {
      document.getElementById("auditFilterForm").reset();
      currentPage = 1;
      fetchLogs();
    });
    document.getElementById("auditActionFilter")?.addEventListener("change", () => {
      currentPage = 1;
      fetchLogs();
    });

    fetchLogs();
  }

  function actionBadgeClass(action) {
    if (action.includes("DUPLICATE") || action.includes("FAILED") || action.includes("REJECT")) return "badge-rejected";
    if (action.includes("APPROV") || action.includes("PAID")) return "badge-approved";
    if (action.includes("OVERRIDE")) return "badge-warning";
    return "badge-submitted";
  }

  async function fetchLogs() {
    const tbody = document.getElementById("auditLogsBody");
    tbody.innerHTML = `<tr><td colspan="5" class="text-center py-4"><span class="spinner-border spinner-border-sm me-2"></span>Loading audit trail...</td></tr>`;

    try {
      const data = await window.IG_API.get("/audit-logs", {
        search: document.getElementById("auditSearch")?.value.trim(),
        action: document.getElementById("auditActionFilter")?.value,
        start_date: document.getElementById("auditStartDate")?.value,
        end_date: document.getElementById("auditEndDate")?.value,
        page: currentPage,
        per_page: 25,
      });

      const actionSelect = document.getElementById("auditActionFilter");
      if (actionSelect && actionSelect.options.length <= 1 && data.available_actions) {
        data.available_actions.forEach((act) => {
          const opt = document.createElement("option");
          opt.value = act;
          opt.textContent = act;
          actionSelect.appendChild(opt);
        });
      }

      const logs = data.audit_logs || [];
      document.getElementById("auditTotalBadge").textContent = `${data.pagination.total} event(s)`;

      if (!logs.length) {
        tbody.innerHTML = `<tr><td colspan="5" class="text-center text-muted py-4">No audit events match your filters.</td></tr>`;
        return;
      }

      tbody.innerHTML = logs
        .map(
          (log) => `
        <tr>
          <td class="small text-muted text-nowrap">${window.IG_UI.formatDateTime(log.created_at)}</td>
          <td>
            <div class="fw-semibold small">${window.IG_UI.escapeHtml(log.user_name || "System")}</div>
            <div class="text-muted" style="font-size:0.72rem;">${window.IG_UI.escapeHtml(log.user_email || "")}</div>
          </td>
          <td><span class="ig-badge ${actionBadgeClass(log.action)} text-mono">${window.IG_UI.escapeHtml(log.action)}</span></td>
          <td class="small text-muted">${window.IG_UI.escapeHtml(log.entity_type)} ${log.entity_id ? `#${window.IG_UI.escapeHtml(log.entity_id)}` : ""}</td>
          <td class="small">${window.IG_UI.escapeHtml(log.description)}</td>
        </tr>
      `
        )
        .join("");

      const pag = data.pagination;
      const pagContainer = document.getElementById("auditPagination");
      if (pag.pages <= 1) {
        pagContainer.innerHTML = "";
        return;
      }
      let html = `<ul class="pagination pagination-sm mb-0">`;
      html += `<li class="page-item ${pag.page <= 1 ? "disabled" : ""}"><button class="page-link" data-page="${pag.page - 1}">Previous</button></li>`;
      html += `<li class="page-item disabled"><span class="page-link">Page ${pag.page} of ${pag.pages}</span></li>`;
      html += `<li class="page-item ${pag.page >= pag.pages ? "disabled" : ""}"><button class="page-link" data-page="${pag.page + 1}">Next</button></li>`;
      html += `</ul>`;
      pagContainer.innerHTML = html;
      pagContainer.querySelectorAll("[data-page]").forEach((btn) =>
        btn.addEventListener("click", () => {
          currentPage = Number(btn.dataset.page);
          fetchLogs();
        })
      );
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="5" class="text-center text-danger py-4">${window.IG_UI.escapeHtml(err.message)}</td></tr>`;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("auditLogsBody")) initAuditPage();
  });
})();
