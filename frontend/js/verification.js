/**
 * Invoice details & automatic verification results controller (invoice-details.html).
 */
(function () {
  let currentInvoice = null;
  let currentUser = null;

  function checkLabel(checkType) {
    const map = {
      required_fields: "Required Field Validation",
      supplier_verification: "Supplier Registry Verification",
      duplicate_detection: "Duplicate Invoice Detection",
      amount_verification: "Amount & Decimal Verification",
      tax_rate_check: "GST Tax Rate Advisory",
    };
    return map[checkType] || checkType;
  }

  function checkClass(status) {
    if (status === "Passed") return "check-passed";
    if (status === "Failed") return "check-failed";
    if (status === "Warning") return "check-warning";
    return "check-review";
  }

  async function initDetailsPage() {
    currentUser = window.IG_AUTH.requireAuth();
    if (!currentUser) return;

    const params = new URLSearchParams(window.location.search);
    const invoiceId = params.get("id");
    if (!invoiceId) {
      window.location.href = "invoices.html";
      return;
    }

    window.IG_UI.renderAppShell({
      activePage: "invoices",
      title: "Invoice Details & Verification",
      subtitle: "Review line items, automated checks, and approval history",
    });

    await loadInvoice(invoiceId);
  }

  async function loadInvoice(invoiceId) {
    const container = document.getElementById("invoiceDetailsContainer");
    try {
      const data = await window.IG_API.get(`/invoices/${invoiceId}`);
      currentInvoice = data.invoice;
      renderDetails(currentInvoice);
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger">${window.IG_UI.escapeHtml(err.message)}</div>`;
    }
  }

  function renderDetails(inv) {
    document.getElementById("invHeadingNumber").textContent = inv.invoice_number;
    document.getElementById("invHeadingStatus").innerHTML = window.IG_UI.statusBadge(inv.status);
    document.getElementById("invHeadingVerif").innerHTML = window.IG_UI.statusBadge(inv.verification_status);

    document.getElementById("invSupplierInfo").innerHTML = `
      <div class="fw-semibold">${window.IG_UI.escapeHtml(inv.supplier?.supplier_name || inv.supplier_name)}</div>
      <div class="small text-muted text-mono">${window.IG_UI.escapeHtml(inv.supplier?.supplier_code || "")}</div>
      <div class="small text-muted">${window.IG_UI.escapeHtml(inv.supplier?.email || "")}</div>
      <div class="small mt-1">${window.IG_UI.statusBadge(inv.supplier_is_active ? "Active" : "Inactive")}</div>
      ${inv.supplier?.gstin ? `<div class="small text-muted mt-1">GSTIN: <span class="text-mono">${window.IG_UI.escapeHtml(inv.supplier.gstin)}</span> <em class="text-secondary">(format check only)</em></div>` : ""}
    `;

    document.getElementById("invMetaInfo").innerHTML = `
      <div class="row g-2 small">
        <div class="col-6 text-muted">Invoice Date</div><div class="col-6 fw-semibold">${window.IG_UI.formatDate(inv.invoice_date)}</div>
        <div class="col-6 text-muted">Due Date</div><div class="col-6 fw-semibold">${window.IG_UI.formatDate(inv.due_date)}</div>
        <div class="col-6 text-muted">Currency</div><div class="col-6 fw-semibold">${window.IG_UI.escapeHtml(inv.currency)}</div>
        <div class="col-6 text-muted">Submitted By</div><div class="col-6 fw-semibold">${window.IG_UI.escapeHtml(inv.created_by_name || "—")}</div>
        <div class="col-6 text-muted">Created At</div><div class="col-6">${window.IG_UI.formatDateTime(inv.created_at)}</div>
      </div>
      ${inv.description ? `<div class="mt-3 pt-2 border-top small text-secondary">${window.IG_UI.escapeHtml(inv.description)}</div>` : ""}
    `;

    // Attachment area
    const attachBox = document.getElementById("invAttachmentArea");
    if (inv.has_attachment) {
      attachBox.innerHTML = `
        <button class="btn btn-sm btn-outline-primary" id="downloadAttachmentBtn">
          <i class="bi bi-download me-1"></i>Download ${window.IG_UI.escapeHtml(inv.attachment_original_name || "Attachment")}
        </button>
      `;
      document.getElementById("downloadAttachmentBtn").addEventListener("click", async () => {
        try {
          await window.IG_API.download(`/invoices/${inv.id}/attachment`, null, inv.attachment_original_name);
        } catch (err) {
          window.IG_UI.showToast(err.message, "error");
        }
      });
    } else {
      attachBox.innerHTML = `<span class="small text-muted">No document attached.</span>`;
    }

    // Line items
    document.getElementById("invItemsBody").innerHTML = (inv.items || [])
      .map(
        (item) => `
      <tr>
        <td>${window.IG_UI.escapeHtml(item.description)}</td>
        <td class="text-end">${item.quantity}</td>
        <td class="text-end">${window.IG_UI.formatCurrency(item.unit_price, inv.currency)}</td>
        <td class="text-end">${item.tax_rate}%</td>
        <td class="text-end">${window.IG_UI.formatCurrency(item.taxable_amount, inv.currency)}</td>
        <td class="text-end">${window.IG_UI.formatCurrency(item.tax_amount, inv.currency)}</td>
        <td class="text-end fw-semibold">${window.IG_UI.formatCurrency(item.total_amount, inv.currency)}</td>
      </tr>
    `
      )
      .join("");

    document.getElementById("invSubtotal").textContent = window.IG_UI.formatCurrency(inv.subtotal, inv.currency);
    document.getElementById("invTax").textContent = window.IG_UI.formatCurrency(inv.tax_amount, inv.currency);
    document.getElementById("invGrandTotal").textContent = window.IG_UI.formatCurrency(inv.grand_total, inv.currency);

    const declaredNote = document.getElementById("invDeclaredNote");
    if (inv.submitted_grand_total !== null && inv.submitted_grand_total !== undefined) {
      declaredNote.classList.remove("d-none");
      const diff = Math.abs(inv.grand_total - inv.submitted_grand_total);
      declaredNote.innerHTML = `Declared total: <strong>${window.IG_UI.formatCurrency(inv.submitted_grand_total, inv.currency)}</strong> ${diff > 0.05 ? `<span class="text-danger fw-semibold">(Mismatch: ${window.IG_UI.formatCurrency(diff, inv.currency)})</span>` : `<span class="text-success">(Matches)</span>`}`;
    } else {
      declaredNote.classList.add("d-none");
    }

    // Verification Results
    const vrContainer = document.getElementById("verificationResultsList");
    const vResults = inv.verification_results || [];
    if (vResults.length === 0) {
      vrContainer.innerHTML = `<div class="empty-state py-3"><i class="bi bi-shield"></i>Not yet verified. Click "Submit &amp; Verify" or "Re-run Verification" to execute checks.</div>`;
    } else {
      vrContainer.innerHTML = vResults
        .map(
          (r) => `
        <div class="check-card ${checkClass(r.result_status)}">
          <div>
            <div class="fw-semibold small">${window.IG_UI.escapeHtml(checkLabel(r.check_type))}</div>
            <div class="small text-secondary mt-1">${window.IG_UI.escapeHtml(r.message)}</div>
            <div class="text-muted mt-1" style="font-size:0.72rem;">Checked: ${window.IG_UI.formatDateTime(r.checked_at)}</div>
          </div>
          <div>${window.IG_UI.statusBadge(r.result_status)}</div>
        </div>
      `
        )
        .join("");
    }

    // Approval History
    const histBody = document.getElementById("approvalHistoryBody");
    const approvals = inv.approvals || [];
    if (approvals.length === 0) {
      histBody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-3">No approval actions recorded yet.</td></tr>`;
    } else {
      histBody.innerHTML = approvals
        .map(
          (a) => `
        <tr>
          <td>
            <div class="fw-semibold small">${window.IG_UI.escapeHtml(a.approver_name || "—")}</div>
            <div class="text-muted" style="font-size:0.72rem;">${window.IG_UI.escapeHtml(a.approver_role || "")}</div>
          </td>
          <td>${window.IG_UI.statusBadge(a.decision.includes("Reject") ? "Rejected" : a.decision.includes("Paid") ? "Paid" : "Approved")} <span class="small ms-1">${window.IG_UI.escapeHtml(a.decision)}</span></td>
          <td class="small">${window.IG_UI.escapeHtml(a.comments || "—")}</td>
          <td class="small text-muted">${window.IG_UI.formatDateTime(a.created_at)}</td>
        </tr>
      `
        )
        .join("");
    }

    renderActions(inv);
  }

  function renderActions(inv) {
    const bar = document.getElementById("invoiceActionButtons");
    const btns = [];
    const role = currentUser.role;
    const isCreator = inv.created_by === currentUser.id;

    if ((role === "admin" || role === "finance") && ["Draft", "Needs Review"].includes(inv.status)) {
      btns.push(`<button class="btn btn-sm btn-ig-primary" id="actSubmitBtn"><i class="bi bi-send-check me-1"></i>Submit &amp; Verify</button>`);
    }
    if (["Draft", "Submitted", "Needs Review", "Pending Approval"].includes(inv.status)) {
      btns.push(`<button class="btn btn-sm btn-outline-primary" id="actVerifyBtn"><i class="bi bi-arrow-repeat me-1"></i>Re-run Verification</button>`);
    }
    if ((role === "admin" || role === "approver") && !isCreator) {
      if (inv.status === "Pending Approval") {
        btns.push(`<button class="btn btn-sm btn-success" id="actApproveBtn"><i class="bi bi-check-lg me-1"></i>Approve</button>`);
      } else if (inv.status === "Needs Review") {
        btns.push(`<button class="btn btn-sm btn-warning" id="actOverrideApproveBtn"><i class="bi bi-shield-exclamation me-1"></i>Override &amp; Approve</button>`);
      }
      if (["Pending Approval", "Needs Review"].includes(inv.status)) {
        btns.push(`<button class="btn btn-sm btn-danger" id="actRejectBtn"><i class="bi bi-x-lg me-1"></i>Reject</button>`);
      }
    }
    if (role === "admin" && inv.status === "Approved") {
      btns.push(`<button class="btn btn-sm btn-dark" id="actMarkPaidBtn"><i class="bi bi-cash-coin me-1"></i>Mark Paid (Demo)</button>`);
    }

    bar.innerHTML = btns.join("");

    document.getElementById("actSubmitBtn")?.addEventListener("click", async () => {
      try {
        const res = await window.IG_API.post(`/invoices/${inv.id}/submit`);
        window.IG_UI.showToast(res.message, res.invoice.status === "Needs Review" ? "warning" : "success");
        renderDetails(res.invoice);
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
      }
    });

    document.getElementById("actVerifyBtn")?.addEventListener("click", async () => {
      try {
        const res = await window.IG_API.post(`/invoices/${inv.id}/verify`);
        window.IG_UI.showToast(`Verification complete: ${res.verification.overall_status}`, "info");
        renderDetails(res.invoice);
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
      }
    });

    document.getElementById("actApproveBtn")?.addEventListener("click", async () => {
      const choice = await window.IG_UI.showConfirmModal({
        title: `Approve ${inv.invoice_number}?`,
        message: "Confirm approval after reviewing line items and verification checks.",
        confirmText: "Approve Invoice",
        confirmClass: "btn-success",
        showInput: true,
        inputLabel: "Approval Notes (optional)",
        inputRequired: false,
      });
      if (!choice.confirmed) return;
      try {
        const res = await window.IG_API.post(`/invoices/${inv.id}/approve`, { comments: choice.value });
        window.IG_UI.showToast(res.message, "success");
        renderDetails(res.invoice);
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
      }
    });

    document.getElementById("actOverrideApproveBtn")?.addEventListener("click", async () => {
      const choice = await window.IG_UI.showConfirmModal({
        title: `Manual Override — ${inv.invoice_number}`,
        message: "This invoice has verification issues. You must document a reason to override. Duplicate failures cannot be overridden.",
        confirmText: "Override & Approve",
        confirmClass: "btn-warning",
        showInput: true,
        inputLabel: "Mandatory Override Reason",
        inputRequired: true,
      });
      if (!choice.confirmed) return;
      try {
        const res = await window.IG_API.post(`/invoices/${inv.id}/approve`, {
          override: true,
          comments: choice.value,
        });
        window.IG_UI.showToast("Manual override recorded and invoice approved.", "warning");
        renderDetails(res.invoice);
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
      }
    });

    document.getElementById("actRejectBtn")?.addEventListener("click", async () => {
      const choice = await window.IG_UI.showConfirmModal({
        title: `Reject ${inv.invoice_number}?`,
        message: "Provide a clear reason for rejecting this invoice. It will be stored in the audit log.",
        confirmText: "Reject Invoice",
        confirmClass: "btn-danger",
        showInput: true,
        inputLabel: "Rejection Reason",
        inputRequired: true,
      });
      if (!choice.confirmed) return;
      try {
        const res = await window.IG_API.post(`/invoices/${inv.id}/reject`, { reason: choice.value });
        window.IG_UI.showToast("Invoice rejected.", "info");
        renderDetails(res.invoice);
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
      }
    });

    document.getElementById("actMarkPaidBtn")?.addEventListener("click", async () => {
      const choice = await window.IG_UI.showConfirmModal({
        title: `Mark ${inv.invoice_number} as Paid (Demo)?`,
        message: "Records a demonstration paid status in the database. No actual bank payment is executed.",
        confirmText: "Mark as Paid",
        confirmClass: "btn-dark",
        showInput: true,
        inputLabel: "Demo Reference Note (optional)",
        inputRequired: false,
      });
      if (!choice.confirmed) return;
      try {
        const res = await window.IG_API.post(`/invoices/${inv.id}/mark-paid`, { reference: choice.value });
        window.IG_UI.showToast(res.message, "success");
        renderDetails(res.invoice);
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("invoiceDetailsContainer")) initDetailsPage();
  });
})();
