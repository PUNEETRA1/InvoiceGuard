/**
 * Supplier management controller for suppliers.html and add-supplier.html.
 */
(function () {
  let editModal = null;
  let historyModal = null;

  async function initListPage() {
    const user = window.IG_AUTH.requireAuth();
    if (!user) return;
    window.IG_UI.renderAppShell({
      activePage: "suppliers",
      title: "Supplier Management",
      subtitle: "Internal registered vendor directory (registry validation only)",
    });

    const addBtn = document.getElementById("addSupplierNavBtn");
    const perms = window.IG_AUTH.getPermissions();
    if (addBtn && user.role !== "admin" && !(user.role === "finance" && perms.can_finance_create_supplier)) {
      addBtn.classList.add("d-none");
    }

    const editModalEl = document.getElementById("editSupplierModal");
    if (editModalEl) editModal = new bootstrap.Modal(editModalEl);
    const histModalEl = document.getElementById("supplierHistoryModal");
    if (histModalEl) historyModal = new bootstrap.Modal(histModalEl);

    const searchInput = document.getElementById("supplierSearch");
    const statusFilter = document.getElementById("supplierStatusFilter");
    document.getElementById("supplierFilterForm")?.addEventListener("submit", (e) => {
      e.preventDefault();
      fetchSuppliers(user);
    });
    statusFilter?.addEventListener("change", () => fetchSuppliers(user));
    searchInput?.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        fetchSuppliers(user);
      }
    });

    document.getElementById("editSupplierForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("editSupplierId").value;
      const payload = {
        supplier_name: document.getElementById("editSupplierName").value.trim(),
        company_name: document.getElementById("editCompanyName").value.trim(),
        email: document.getElementById("editSupplierEmail").value.trim(),
        phone: document.getElementById("editSupplierPhone").value.trim(),
        address: document.getElementById("editSupplierAddress").value.trim(),
        gstin: document.getElementById("editSupplierGstin").value.trim(),
      };
      try {
        await window.IG_API.put(`/suppliers/${id}`, payload);
        editModal?.hide();
        window.IG_UI.showToast("Supplier updated successfully.", "success");
        fetchSuppliers(user);
      } catch (err) {
        const msg = err.payload?.details?.join(" ") || err.message;
        window.IG_UI.showToast(msg, "error");
      }
    });

    fetchSuppliers(user);
  }

  async function fetchSuppliers(user) {
    const tbody = document.getElementById("suppliersTableBody");
    if (!tbody) return;
    tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4"><span class="spinner-border spinner-border-sm me-2"></span>Loading suppliers...</td></tr>`;

    try {
      const data = await window.IG_API.get("/suppliers", {
        search: document.getElementById("supplierSearch")?.value.trim(),
        status: document.getElementById("supplierStatusFilter")?.value,
      });

      const list = data.suppliers || [];
      const countEl = document.getElementById("supplierCountBadge");
      if (countEl) countEl.textContent = `${data.pagination.total} supplier(s)`;

      if (list.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="text-center text-muted py-4">No suppliers match the selected filters.</td></tr>`;
        return;
      }

      tbody.innerHTML = list
        .map((s) => {
          const adminBtns =
            user.role === "admin"
              ? `
                <button class="btn btn-sm btn-outline-primary" data-edit='${s.id}' title="Edit"><i class="bi bi-pencil"></i></button>
                <button class="btn btn-sm ${s.is_active ? "btn-outline-danger" : "btn-outline-success"}" data-toggle="${s.id}" data-active="${s.is_active}" title="${s.is_active ? "Deactivate" : "Activate"}">
                  <i class="bi ${s.is_active ? "bi-slash-circle" : "bi-check-circle"}"></i>
                </button>
              `
              : "";
          return `
            <tr>
              <td><span class="text-mono fw-semibold">${window.IG_UI.escapeHtml(s.supplier_code)}</span></td>
              <td>
                <div class="fw-semibold">${window.IG_UI.escapeHtml(s.supplier_name)}</div>
                <div class="small text-muted">${window.IG_UI.escapeHtml(s.company_name || "")}</div>
              </td>
              <td>
                <div class="small">${window.IG_UI.escapeHtml(s.email)}</div>
                <div class="small text-muted">${window.IG_UI.escapeHtml(s.phone)}</div>
              </td>
              <td><span class="text-mono small">${window.IG_UI.escapeHtml(s.gstin || "—")}</span></td>
              <td><span class="badge bg-light text-dark border">${s.invoice_count ?? 0}</span></td>
              <td>${window.IG_UI.statusBadge(s.status)}</td>
              <td class="text-end text-nowrap">
                <button class="btn btn-sm btn-outline-secondary" data-history="${s.id}" title="Invoice History"><i class="bi bi-clock-history"></i></button>
                ${adminBtns}
              </td>
            </tr>
          `;
        })
        .join("");

      tbody.querySelectorAll("[data-history]").forEach((btn) =>
        btn.addEventListener("click", () => openHistory(btn.dataset.history))
      );
      tbody.querySelectorAll("[data-edit]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const sup = list.find((item) => String(item.id) === btn.dataset.edit);
          if (!sup) return;
          document.getElementById("editSupplierId").value = sup.id;
          document.getElementById("editSupplierName").value = sup.supplier_name;
          document.getElementById("editCompanyName").value = sup.company_name || "";
          document.getElementById("editSupplierEmail").value = sup.email;
          document.getElementById("editSupplierPhone").value = sup.phone;
          document.getElementById("editSupplierAddress").value = sup.address;
          document.getElementById("editSupplierGstin").value = sup.gstin || "";
          editModal?.show();
        })
      );
      tbody.querySelectorAll("[data-toggle]").forEach((btn) =>
        btn.addEventListener("click", async () => {
          const currentlyActive = btn.dataset.active === "true";
          const res = await window.IG_UI.showConfirmModal({
            title: currentlyActive ? "Deactivate Supplier?" : "Activate Supplier?",
            message: currentlyActive
              ? "Inactive suppliers will fail internal verification checks on future invoice submissions."
              : "Reactivating this supplier allows new invoices to pass supplier verification.",
            confirmText: currentlyActive ? "Deactivate" : "Activate",
            confirmClass: currentlyActive ? "btn-danger" : "btn-success",
          });
          if (!res.confirmed) return;
          try {
            await window.IG_API.patch(`/suppliers/${btn.dataset.toggle}/status`, {
              is_active: !currentlyActive,
            });
            window.IG_UI.showToast(
              `Supplier ${currentlyActive ? "deactivated" : "activated"}.`,
              "success"
            );
            fetchSuppliers(user);
          } catch (err) {
            window.IG_UI.showToast(err.message, "error");
          }
        })
      );
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center text-danger py-4">${window.IG_UI.escapeHtml(err.message)}</td></tr>`;
    }
  }

  async function openHistory(supplierId) {
    try {
      const data = await window.IG_API.get(`/suppliers/${supplierId}`);
      const sup = data.supplier;
      document.getElementById("historySupplierTitle").textContent = `${sup.supplier_name} (${sup.supplier_code})`;
      const body = document.getElementById("historySupplierBody");
      const invoices = sup.invoices || [];
      if (invoices.length === 0) {
        body.innerHTML = `<div class="empty-state py-3"><i class="bi bi-receipt"></i>No invoices recorded for this supplier.</div>`;
      } else {
        body.innerHTML = `
          <div class="table-responsive">
            <table class="table ig-table">
              <thead><tr><th>Invoice #</th><th>Date</th><th>Amount</th><th>Status</th></tr></thead>
              <tbody>
                ${invoices
                  .map(
                    (i) => `
                  <tr>
                    <td><a href="invoice-details.html?id=${i.id}" class="text-mono fw-semibold text-primary">${window.IG_UI.escapeHtml(i.invoice_number)}</a></td>
                    <td>${window.IG_UI.formatDate(i.invoice_date)}</td>
                    <td>${window.IG_UI.formatCurrency(i.grand_total, i.currency)}</td>
                    <td>${window.IG_UI.statusBadge(i.status)}</td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
      }
      historyModal?.show();
    } catch (err) {
      window.IG_UI.showToast(err.message, "error");
    }
  }

  function initAddPage() {
    const perms = window.IG_AUTH.getPermissions();
    const allowed = perms.can_finance_create_supplier ? ["admin", "finance"] : ["admin"];
    const user = window.IG_AUTH.requireAuth(allowed);
    if (!user) return;

    window.IG_UI.renderAppShell({
      activePage: "add-supplier",
      title: "Register New Supplier",
      subtitle: "Add a vendor record to the internal supplier registry",
    });

    const form = document.getElementById("addSupplierForm");
    if (!form) return;

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const alertBox = document.getElementById("supplierFormAlert");
      alertBox.classList.add("d-none");

      const submitBtn = document.getElementById("saveSupplierBtn");
      submitBtn.disabled = true;

      const payload = {
        supplier_name: document.getElementById("supplierName").value.trim(),
        company_name: document.getElementById("companyName").value.trim(),
        supplier_code: document.getElementById("supplierCode").value.trim(),
        email: document.getElementById("supplierEmail").value.trim(),
        phone: document.getElementById("supplierPhone").value.trim(),
        address: document.getElementById("supplierAddress").value.trim(),
        gstin: document.getElementById("supplierGstin").value.trim(),
      };

      try {
        await window.IG_API.post("/suppliers", payload);
        window.IG_UI.showToast("Supplier registered successfully.", "success");
        setTimeout(() => (window.location.href = "suppliers.html"), 700);
      } catch (err) {
        const details = err.payload?.details?.length
          ? `<ul class="mb-0 mt-1">${err.payload.details.map((d) => `<li>${window.IG_UI.escapeHtml(d)}</li>`).join("")}</ul>`
          : "";
        alertBox.className = "alert alert-danger small";
        alertBox.innerHTML = `<strong>${window.IG_UI.escapeHtml(err.message)}</strong>${details}`;
        alertBox.classList.remove("d-none");
        submitBtn.disabled = false;
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("suppliersTableBody")) initListPage();
    if (document.getElementById("addSupplierForm")) initAddPage();
  });
})();
