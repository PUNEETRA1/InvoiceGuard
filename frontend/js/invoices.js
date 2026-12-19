/**
 * Invoices listing & invoice creation form controllers.
 */
(function () {
  let currentPage = 1;

  function round2(val) {
    return Math.round((Number(val || 0) + Number.EPSILON) * 100) / 100;
  }

  async function loadSupplierOptions(selectEl, includeInactive = true) {
    if (!selectEl) return;
    try {
      const data = await window.IG_API.get("/suppliers", { per_page: 100 });
      const firstOpt = selectEl.querySelector("option")?.outerHTML || `<option value="">Select supplier...</option>`;
      selectEl.innerHTML =
        firstOpt +
        (data.suppliers || [])
          .filter((s) => includeInactive || s.is_active)
          .map(
            (s) =>
              `<option value="${s.id}">${window.IG_UI.escapeHtml(s.supplier_name)} (${window.IG_UI.escapeHtml(s.supplier_code)})${s.is_active ? "" : " — INACTIVE"}</option>`
          )
          .join("");
    } catch (err) {
      window.IG_UI.showToast("Could not load suppliers list.", "error");
    }
  }

  // ---- Invoice Listing Page ----
  async function initListPage() {
    const user = window.IG_AUTH.requireAuth();
    if (!user) return;

    window.IG_UI.renderAppShell({
      activePage: "invoices",
      title: "Invoices",
      subtitle: user.role === "finance" ? "Track and submit your invoices" : "All submitted invoices across suppliers",
    });

    const newBtn = document.getElementById("newInvoiceBtn");
    if (newBtn && user.role === "approver") newBtn.classList.add("d-none");

    await loadSupplierOptions(document.getElementById("filterSupplier"), true);

    document.getElementById("invoiceFilterForm")?.addEventListener("submit", (e) => {
      e.preventDefault();
      currentPage = 1;
      fetchInvoices(user);
    });
    document.getElementById("resetFiltersBtn")?.addEventListener("click", () => {
      document.getElementById("invoiceFilterForm").reset();
      currentPage = 1;
      fetchInvoices(user);
    });
    ["filterStatus", "filterSupplier"].forEach((id) => {
      document.getElementById(id)?.addEventListener("change", () => {
        currentPage = 1;
        fetchInvoices(user);
      });
    });

    fetchInvoices(user);
  }

  async function fetchInvoices(user) {
    const tbody = document.getElementById("invoicesTableBody");
    tbody.innerHTML = `<tr><td colspan="8" class="text-center py-4"><span class="spinner-border spinner-border-sm me-2"></span>Loading invoices...</td></tr>`;

    try {
      const data = await window.IG_API.get("/invoices", {
        search: document.getElementById("filterSearch")?.value.trim(),
        status: document.getElementById("filterStatus")?.value,
        supplier_id: document.getElementById("filterSupplier")?.value,
        start_date: document.getElementById("filterStartDate")?.value,
        end_date: document.getElementById("filterEndDate")?.value,
        page: currentPage,
        per_page: 12,
      });

      const list = data.invoices || [];
      const pag = data.pagination;
      document.getElementById("invoiceTotalBadge").textContent = `${pag.total} invoice(s)`;

      if (list.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-center text-muted py-4">No invoices found matching your criteria.</td></tr>`;
        renderPagination(pag, user);
        return;
      }

      tbody.innerHTML = list
        .map(
          (inv) => `
        <tr>
          <td>
            <a href="invoice-details.html?id=${inv.id}" class="text-mono fw-semibold text-primary">${window.IG_UI.escapeHtml(inv.invoice_number)}</a>
            ${inv.has_attachment ? `<i class="bi bi-paperclip text-muted ms-1" title="Has attachment"></i>` : ""}
          </td>
          <td>
            <div>${window.IG_UI.escapeHtml(inv.supplier_name || "—")}</div>
            ${inv.supplier_is_active ? "" : `<span class="small text-danger">Inactive supplier</span>`}
          </td>
          <td>${window.IG_UI.formatDate(inv.invoice_date)}</td>
          <td class="fw-semibold">${window.IG_UI.formatCurrency(inv.grand_total, inv.currency)}</td>
          <td>${window.IG_UI.statusBadge(inv.verification_status)}</td>
          <td>${window.IG_UI.statusBadge(inv.status)}</td>
          <td class="small text-muted">${window.IG_UI.escapeHtml(inv.created_by_name || "—")}</td>
          <td class="text-end text-nowrap">
            <a href="invoice-details.html?id=${inv.id}" class="btn btn-sm btn-outline-primary">
              <i class="bi bi-eye me-1"></i>View
            </a>
          </td>
        </tr>
      `
        )
        .join("");

      renderPagination(pag, user);
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center text-danger py-4">${window.IG_UI.escapeHtml(err.message)}</td></tr>`;
    }
  }

  function renderPagination(pag, user) {
    const container = document.getElementById("invoicesPagination");
    if (!container) return;
    if (!pag || pag.pages <= 1) {
      container.innerHTML = "";
      return;
    }
    let html = `<ul class="pagination pagination-sm mb-0">`;
    html += `<li class="page-item ${pag.page <= 1 ? "disabled" : ""}"><button class="page-link" data-page="${pag.page - 1}">Previous</button></li>`;
    for (let p = 1; p <= pag.pages; p++) {
      html += `<li class="page-item ${p === pag.page ? "active" : ""}"><button class="page-link" data-page="${p}">${p}</button></li>`;
    }
    html += `<li class="page-item ${pag.page >= pag.pages ? "disabled" : ""}"><button class="page-link" data-page="${pag.page + 1}">Next</button></li>`;
    html += `</ul>`;
    container.innerHTML = html;

    container.querySelectorAll("[data-page]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const next = Number(btn.dataset.page);
        if (next >= 1 && next <= pag.pages) {
          currentPage = next;
          fetchInvoices(user);
        }
      })
    );
  }

  // ---- Add Invoice Page ----
  async function initAddPage() {
    const user = window.IG_AUTH.requireAuth(["admin", "finance"]);
    if (!user) return;

    window.IG_UI.renderAppShell({
      activePage: "add-invoice",
      title: "Submit New Invoice",
      subtitle: "Enter invoice details, line items, and optional supporting document",
    });

    await loadSupplierOptions(document.getElementById("supplierSelect"), true);

    const today = new Date().toISOString().split("T")[0];
    const due = new Date(Date.now() + 30 * 86400000).toISOString().split("T")[0];
    document.getElementById("invoiceDate").value = today;
    document.getElementById("dueDate").value = due;

    const lineItemsBody = document.getElementById("lineItemsBody");
    const addRow = () => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><input type="text" class="form-control form-control-sm item-desc" placeholder="Product or service description" required></td>
        <td style="width:95px;"><input type="number" class="form-control form-control-sm item-qty" min="0.01" step="0.01" value="1" required></td>
        <td style="width:130px;"><input type="number" class="form-control form-control-sm item-price" min="0" step="0.01" value="0.00" required></td>
        <td style="width:105px;">
          <input type="number" class="form-control form-control-sm item-tax" min="0" max="100" step="0.01" value="18" required>
        </td>
        <td class="text-end align-middle fw-semibold small text-nowrap item-total" style="width:130px;">₹0.00</td>
        <td class="text-end align-middle" style="width:45px;">
          <button type="button" class="btn btn-sm btn-outline-danger remove-item-btn" title="Remove row"><i class="bi bi-trash"></i></button>
        </td>
      `;
      lineItemsBody.appendChild(tr);

      tr.querySelectorAll("input").forEach((inp) => inp.addEventListener("input", recalcTotals));
      tr.querySelector(".remove-item-btn").addEventListener("click", () => {
        if (lineItemsBody.children.length > 1) {
          tr.remove();
          recalcTotals();
        } else {
          window.IG_UI.showToast("At least one line item is required.", "warning");
        }
      });
      recalcTotals();
    };

    function recalcTotals() {
      const currency = document.getElementById("currencySelect").value || "INR";
      let subtotal = 0;
      let taxTotal = 0;
      lineItemsBody.querySelectorAll("tr").forEach((tr) => {
        const qty = Number(tr.querySelector(".item-qty").value || 0);
        const price = Number(tr.querySelector(".item-price").value || 0);
        const rate = Number(tr.querySelector(".item-tax").value || 0);
        const taxable = round2(qty * price);
        const tax = round2((taxable * rate) / 100);
        const rowTotal = round2(taxable + tax);
        subtotal += taxable;
        taxTotal += tax;
        tr.querySelector(".item-total").textContent = window.IG_UI.formatCurrency(rowTotal, currency);
      });
      const grand = round2(subtotal + taxTotal);
      document.getElementById("calcSubtotal").textContent = window.IG_UI.formatCurrency(subtotal, currency);
      document.getElementById("calcTax").textContent = window.IG_UI.formatCurrency(taxTotal, currency);
      document.getElementById("calcGrandTotal").textContent = window.IG_UI.formatCurrency(grand, currency);
    }

    document.getElementById("addLineItemBtn")?.addEventListener("click", addRow);
    document.getElementById("currencySelect")?.addEventListener("change", recalcTotals);
    addRow();

    let submitMode = "verify";
    document.getElementById("saveDraftBtn")?.addEventListener("click", () => (submitMode = "draft"));
    document.getElementById("submitVerifyBtn")?.addEventListener("click", () => (submitMode = "verify"));

    document.getElementById("addInvoiceForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const alertBox = document.getElementById("invoiceFormAlert");
      alertBox.classList.add("d-none");

      const items = [];
      lineItemsBody.querySelectorAll("tr").forEach((tr) => {
        items.push({
          description: tr.querySelector(".item-desc").value.trim(),
          quantity: tr.querySelector(".item-qty").value,
          unit_price: tr.querySelector(".item-price").value,
          tax_rate: tr.querySelector(".item-tax").value,
        });
      });

      const formData = new FormData();
      formData.append("invoice_number", document.getElementById("invoiceNumber").value.trim());
      formData.append("supplier_id", document.getElementById("supplierSelect").value);
      formData.append("invoice_date", document.getElementById("invoiceDate").value);
      formData.append("due_date", document.getElementById("dueDate").value);
      formData.append("currency", document.getElementById("currencySelect").value);
      formData.append("description", document.getElementById("invoiceDescription").value.trim());
      formData.append("items", JSON.stringify(items));
      formData.append("auto_submit", submitMode === "verify" ? "true" : "false");

      const declaredTotal = document.getElementById("declaredGrandTotal")?.value.trim();
      if (declaredTotal) {
        formData.append("submitted_grand_total", declaredTotal);
      }

      const fileInput = document.getElementById("invoiceAttachment");
      if (fileInput?.files?.length > 0) {
        formData.append("attachment", fileInput.files[0]);
      }

      const draftBtn = document.getElementById("saveDraftBtn");
      const verifyBtn = document.getElementById("submitVerifyBtn");
      draftBtn.disabled = true;
      verifyBtn.disabled = true;

      try {
        const res = await window.IG_API.postForm("/invoices", formData);
        const inv = res.invoice;
        window.IG_UI.showToast(
          submitMode === "verify"
            ? `Invoice submitted — Status: ${inv.status}`
            : "Invoice saved as Draft.",
          inv.status === "Needs Review" ? "warning" : "success"
        );
        setTimeout(() => {
          window.location.href = `invoice-details.html?id=${inv.id}`;
        }, 700);
      } catch (err) {
        draftBtn.disabled = false;
        verifyBtn.disabled = false;

        if (err.status === 409 && err.payload?.duplicate) {
          const existing = err.payload.existing_invoice;
          alertBox.className = "alert alert-danger";
          alertBox.innerHTML = `
            <div class="fw-bold mb-1"><i class="bi bi-exclamation-octagon-fill me-1"></i>Duplicate Invoice Detected</div>
            <div class="small">${window.IG_UI.escapeHtml(err.message)}</div>
            ${
              existing
                ? `<div class="small mt-2">Existing reference: <strong>${window.IG_UI.escapeHtml(existing.invoice_number)}</strong> (Status: ${window.IG_UI.escapeHtml(existing.status)}, Amount: ${window.IG_UI.formatCurrency(existing.grand_total)}) — <a href="invoice-details.html?id=${existing.id}" class="alert-link">View existing invoice</a>.</div>`
                : ""
            }
            <div class="small text-muted mt-1">This duplicate attempt has been logged for audit review.</div>
          `;
          alertBox.classList.remove("d-none");
          window.IG_UI.showToast("Duplicate Invoice Detected and logged.", "error");
          return;
        }

        const details = err.payload?.details?.length
          ? `<ul class="mb-0 mt-1 small">${err.payload.details.map((d) => `<li>${window.IG_UI.escapeHtml(d)}</li>`).join("")}</ul>`
          : "";
        alertBox.className = "alert alert-danger small";
        alertBox.innerHTML = `<strong>${window.IG_UI.escapeHtml(err.message)}</strong>${details}`;
        alertBox.classList.remove("d-none");
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("invoicesTableBody")) initListPage();
    if (document.getElementById("addInvoiceForm")) initAddPage();
  });
})();
