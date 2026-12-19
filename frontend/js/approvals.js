/**
 * Pending approvals & approval history controller (approvals.html).
 */
(function () {
  let currentUser = null;

  async function initApprovalsPage() {
    currentUser = window.IG_AUTH.requireAuth(["admin", "approver"]);
    if (!currentUser) return;

    window.IG_UI.renderAppShell({
      activePage: "approvals",
      title: "Approvals Workspace",
      subtitle: "Review verified invoices and manage approval or rejection decisions",
    });

    document.getElementById("includeReviewToggle")?.addEventListener("change", loadPending);

    await Promise.all([loadPending(), loadHistory()]);
  }

  async function loadPending() {
    const tbody = document.getElementById("pendingApprovalsBody");
    const includeReview = document.getElementById("includeReviewToggle")?.checked ?? true;
    tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4"><span class="spinner-border spinner-border-sm me-2"></span>Loading approval queue...</td></tr>`;

    try {
      const data = await window.IG_API.get("/approvals/pending", {
        include_review: includeReview ? "true" : "false",
      });
      const list = data.invoices || [];
      document.getElementById("pendingCountBadge").textContent = `${list.length} awaiting action`;

      if (list.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="text-center text-muted py-4">No invoices are currently waiting for approval.</td></tr>`;
        return;
      }

      tbody.innerHTML = list
        .map((inv) => {
          const isOwn = inv.created_by === currentUser.id;
          const isReview = inv.status === "Needs Review";
          return `
            <tr>
              <td><a href="invoice-details.html?id=${inv.id}" class="text-mono fw-semibold text-primary">${window.IG_UI.escapeHtml(inv.invoice_number)}</a></td>
              <td>${window.IG_UI.escapeHtml(inv.supplier_name || "—")}</td>
              <td>${window.IG_UI.formatDate(inv.invoice_date)}</td>
              <td class="fw-semibold">${window.IG_UI.formatCurrency(inv.grand_total, inv.currency)}</td>
              <td>${window.IG_UI.statusBadge(inv.verification_status)}</td>
              <td>${window.IG_UI.statusBadge(inv.status)}</td>
              <td class="text-end text-nowrap">
                <a href="invoice-details.html?id=${inv.id}" class="btn btn-sm btn-outline-secondary" title="Review Details"><i class="bi bi-eye"></i></a>
                ${
                  isOwn
                    ? `<span class="badge bg-light text-muted border ms-1" title="Segregation of duties">Own submission</span>`
                    : `
                      <button class="btn btn-sm ${isReview ? "btn-warning" : "btn-success"}" data-approve="${inv.id}" data-number="${window.IG_UI.escapeHtml(inv.invoice_number)}" data-override="${isReview}">
                        <i class="bi bi-check-lg me-1"></i>${isReview ? "Override" : "Approve"}
                      </button>
                      <button class="btn btn-sm btn-danger" data-reject="${inv.id}" data-number="${window.IG_UI.escapeHtml(inv.invoice_number)}">
                        <i class="bi bi-x-lg"></i>
                      </button>
                    `
                }
              </td>
            </tr>
          `;
        })
        .join("");

      tbody.querySelectorAll("[data-approve]").forEach((btn) =>
        btn.addEventListener("click", async () => {
          const isOverride = btn.dataset.override === "true";
          const res = await window.IG_UI.showConfirmModal({
            title: isOverride ? `Override & Approve ${btn.dataset.number}` : `Approve ${btn.dataset.number}`,
            message: isOverride
              ? "Provide a documented reason to override verification warnings/failures (duplicate failures cannot be overridden)."
              : "Approve this verified invoice for payment tracking?",
            confirmText: isOverride ? "Override & Approve" : "Approve",
            confirmClass: isOverride ? "btn-warning" : "btn-success",
            showInput: true,
            inputLabel: isOverride ? "Mandatory Override Reason" : "Comments (optional)",
            inputRequired: isOverride,
          });
          if (!res.confirmed) return;
          try {
            await window.IG_API.post(`/invoices/${btn.dataset.approve}/approve`, {
              override: isOverride,
              comments: res.value,
            });
            window.IG_UI.showToast("Approval decision saved.", "success");
            loadPending();
            loadHistory();
          } catch (err) {
            window.IG_UI.showToast(err.message, "error");
          }
        })
      );

      tbody.querySelectorAll("[data-reject]").forEach((btn) =>
        btn.addEventListener("click", async () => {
          const res = await window.IG_UI.showConfirmModal({
            title: `Reject ${btn.dataset.number}`,
            message: "Enter the rejection reason to record in the audit trail.",
            confirmText: "Reject Invoice",
            confirmClass: "btn-danger",
            showInput: true,
            inputLabel: "Rejection Reason",
            inputRequired: true,
          });
          if (!res.confirmed) return;
          try {
            await window.IG_API.post(`/invoices/${btn.dataset.reject}/reject`, {
              reason: res.value,
            });
            window.IG_UI.showToast("Invoice rejected.", "info");
            loadPending();
            loadHistory();
          } catch (err) {
            window.IG_UI.showToast(err.message, "error");
          }
        })
      );
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center text-danger py-4">${window.IG_UI.escapeHtml(err.message)}</td></tr>`;
    }
  }

  async function loadHistory() {
    const tbody = document.getElementById("approvalsHistoryBody");
    try {
      const data = await window.IG_API.get("/approvals/history");
      const list = data.history || [];
      if (list.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" class="text-center text-muted py-3">No approval history yet.</td></tr>`;
        return;
      }
      tbody.innerHTML = list
        .map(
          (a) => `
        <tr>
          <td><a href="invoice-details.html?id=${a.invoice_id}" class="text-mono fw-semibold text-primary">${window.IG_UI.escapeHtml(a.invoice_number || "#" + a.invoice_id)}</a></td>
          <td>${window.IG_UI.escapeHtml(a.approver_name || "—")}</td>
          <td>${window.IG_UI.statusBadge(a.decision.includes("Reject") ? "Rejected" : a.decision.includes("Paid") ? "Paid" : "Approved")} <span class="small ms-1">${window.IG_UI.escapeHtml(a.decision)}</span></td>
          <td class="small">${window.IG_UI.escapeHtml(a.comments || "—")}</td>
          <td class="small text-muted">${window.IG_UI.formatDateTime(a.created_at)}</td>
        </tr>
      `
        )
        .join("");
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="5" class="text-center text-danger py-3">${window.IG_UI.escapeHtml(err.message)}</td></tr>`;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("pendingApprovalsBody")) initApprovalsPage();
  });
})();
