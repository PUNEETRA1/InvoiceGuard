/**
 * Shared UI shell builder (sidebar, topbar, toasts, confirmation modal, formatters).
 */
(function () {
  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatCurrency(amount, currency = "INR") {
    const num = Number(amount || 0);
    try {
      return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: currency || "INR",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(num);
    } catch (_) {
      return `${currency} ${num.toFixed(2)}`;
    }
  }

  function formatDate(dateStr) {
    if (!dateStr) return "—";
    const d = new Date(dateStr);
    if (Number.isNaN(d.getTime())) return dateStr;
    return d.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  }

  function formatDateTime(dateStr) {
    if (!dateStr) return "—";
    const d = new Date(dateStr);
    if (Number.isNaN(d.getTime())) return dateStr;
    return d.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function statusBadge(status) {
    const normalized = String(status || "Draft").toLowerCase().replace(/\s+/g, "-");
    return `<span class="ig-badge badge-${escapeHtml(normalized)}"><span class="ig-badge-dot"></span>${escapeHtml(status || "Draft")}</span>`;
  }

  function roleBadge(role) {
    const labels = { admin: "Admin", finance: "Finance", approver: "Approver" };
    const safeRole = String(role || "finance").toLowerCase();
    return `<span class="ig-badge badge-role-${escapeHtml(safeRole)}">${escapeHtml(labels[safeRole] || role)}</span>`;
  }

  function showToast(message, type = "info", title) {
    let container = document.getElementById("igToastContainer");
    if (!container) {
      container = document.createElement("div");
      container.id = "igToastContainer";
      container.className = "toast-container-fixed";
      document.body.appendChild(container);
    }

    const styles = {
      success: { bg: "border-success", icon: "bi-check-circle-fill text-success", heading: "Success" },
      error: { bg: "border-danger", icon: "bi-x-circle-fill text-danger", heading: "Error" },
      warning: { bg: "border-warning", icon: "bi-exclamation-triangle-fill text-warning", heading: "Attention" },
      info: { bg: "border-primary", icon: "bi-info-circle-fill text-primary", heading: "Info" },
    };
    const meta = styles[type] || styles.info;

    const el = document.createElement("div");
    el.className = `toast show bg-white border-start border-4 ${meta.bg} shadow-sm`;
    el.setAttribute("role", "alert");
    el.innerHTML = `
      <div class="toast-body d-flex align-items-start gap-2 p-3">
        <i class="bi ${meta.icon} fs-5 mt-1"></i>
        <div class="flex-grow-1">
          <div class="fw-semibold small">${escapeHtml(title || meta.heading)}</div>
          <div class="small text-secondary">${escapeHtml(message)}</div>
        </div>
        <button type="button" class="btn-close btn-sm" aria-label="Close"></button>
      </div>
    `;
    el.querySelector(".btn-close").addEventListener("click", () => el.remove());
    container.appendChild(el);
    setTimeout(() => el.remove(), 5000);
  }

  function showConfirmModal({ title, message, confirmText = "Confirm", confirmClass = "btn-danger", showInput = false, inputLabel = "Reason / Comments", inputRequired = false }) {
    return new Promise((resolve) => {
      const existing = document.getElementById("igConfirmModal");
      if (existing) existing.remove();

      const wrapper = document.createElement("div");
      wrapper.innerHTML = `
        <div class="modal fade" id="igConfirmModal" tabindex="-1" aria-hidden="true">
          <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content border-0 shadow">
              <div class="modal-header">
                <h5 class="modal-title fw-bold">${escapeHtml(title)}</h5>
                <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
              </div>
              <div class="modal-body">
                <p class="mb-2 text-secondary">${escapeHtml(message)}</p>
                ${showInput ? `
                  <div class="mt-3">
                    <label class="form-label" for="igModalInput">${escapeHtml(inputLabel)} ${inputRequired ? '<span class="text-danger">*</span>' : ""}</label>
                    <textarea class="form-control" id="igModalInput" rows="3" placeholder="Enter details..."></textarea>
                    <div class="invalid-feedback">This field is required.</div>
                  </div>
                ` : ""}
              </div>
              <div class="modal-footer">
                <button type="button" class="btn btn-light" data-bs-dismiss="modal">Cancel</button>
                <button type="button" class="btn ${escapeHtml(confirmClass)}" id="igModalConfirmBtn">${escapeHtml(confirmText)}</button>
              </div>
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(wrapper.firstElementChild);
      const modalEl = document.getElementById("igConfirmModal");
      const bsModal = new bootstrap.Modal(modalEl);
      let resolved = false;

      modalEl.querySelector("#igModalConfirmBtn").addEventListener("click", () => {
        if (showInput) {
          const inputEl = modalEl.querySelector("#igModalInput");
          const val = inputEl.value.trim();
          if (inputRequired && !val) {
            inputEl.classList.add("is-invalid");
            return;
          }
          resolved = true;
          bsModal.hide();
          resolve({ confirmed: true, value: val });
        } else {
          resolved = true;
          bsModal.hide();
          resolve({ confirmed: true, value: "" });
        }
      });

      modalEl.addEventListener("hidden.bs.modal", () => {
        if (!resolved) resolve({ confirmed: false, value: "" });
        modalEl.remove();
      });

      bsModal.show();
    });
  }

  function renderAppShell({ activePage, title, subtitle }) {
    const user = window.IG_AUTH.getCurrentUser();
    if (!user) return;
    const role = user.role;
    const perms = window.IG_AUTH.getPermissions();

    const navItems = [
      { section: "Overview" },
      { id: "dashboard", label: "Dashboard", href: "dashboard.html", icon: "bi-grid-1x2-fill", roles: ["admin", "finance", "approver"] },
      { section: "Operations" },
      { id: "invoices", label: "Invoices", href: "invoices.html", icon: "bi-receipt-cutoff", roles: ["admin", "finance", "approver"] },
      { id: "add-invoice", label: "Submit Invoice", href: "add-invoice.html", icon: "bi-plus-square-fill", roles: ["admin", "finance"] },
      { id: "approvals", label: "Pending Approvals", href: "approvals.html", icon: "bi-shield-check", roles: ["admin", "approver"] },
      { id: "suppliers", label: "Suppliers", href: "suppliers.html", icon: "bi-building", roles: ["admin", "finance", "approver"] },
      {
        id: "add-supplier",
        label: "Add Supplier",
        href: "add-supplier.html",
        icon: "bi-building-add",
        roles: perms.can_finance_create_supplier ? ["admin", "finance"] : ["admin"],
      },
      { section: "Analytics & Control" },
      { id: "reports", label: "Reports & Analytics", href: "reports.html", icon: "bi-bar-chart-line-fill", roles: ["admin", "finance", "approver"] },
      { id: "users", label: "User Management", href: "users.html", icon: "bi-people-fill", roles: ["admin"] },
      { id: "audit-logs", label: "Audit Logs", href: "audit-logs.html", icon: "bi-journal-text", roles: ["admin"] },
    ];

    const navHtml = navItems
      .filter((item) => item.section || item.roles.includes(role))
      .map((item) => {
        if (item.section) {
          return `<div class="sidebar-section-label">${escapeHtml(item.section)}</div>`;
        }
        const activeClass = item.id === activePage ? "active" : "";
        return `
          <a href="${item.href}" class="sidebar-link ${activeClass}">
            <i class="bi ${item.icon}"></i>
            <span>${escapeHtml(item.label)}</span>
          </a>
        `;
      })
      .join("");

    const initials = (user.name || "U")
      .split(" ")
      .map((p) => p[0])
      .slice(0, 2)
      .join("")
      .toUpperCase();

    const sidebarMount = document.getElementById("sidebarMount");
    if (sidebarMount) {
      sidebarMount.innerHTML = `
        <div class="sidebar-backdrop" id="sidebarBackdrop"></div>
        <aside class="ig-sidebar" id="igSidebar">
          <a href="dashboard.html" class="sidebar-brand">
            <img src="assets/logo.svg" alt="InvoiceGuard Logo">
            <div>
              <div class="sidebar-brand-title">InvoiceGuard</div>
              <div class="sidebar-brand-sub">Verification Suite</div>
            </div>
          </a>
          <nav class="sidebar-nav">${navHtml}</nav>
          <div class="sidebar-footer">
            <button type="button" class="btn btn-outline-light btn-sm w-100" id="sidebarLogoutBtn">
              <i class="bi bi-box-arrow-left me-1"></i> Sign Out
            </button>
          </div>
        </aside>
      `;
    }

    const topbarMount = document.getElementById("topbarMount");
    if (topbarMount) {
      topbarMount.innerHTML = `
        <header class="ig-topbar">
          <div class="d-flex align-items-center gap-3">
            <button type="button" class="btn btn-light btn-sm d-lg-none" id="mobileMenuBtn" aria-label="Toggle Menu">
              <i class="bi bi-list fs-5"></i>
            </button>
            <div>
              <h1 class="topbar-title">${escapeHtml(title)}</h1>
              <p class="topbar-subtitle">${escapeHtml(subtitle || "Enterprise Invoice Verification & Approval System")}</p>
            </div>
          </div>
          <div class="d-flex align-items-center gap-3">
            <div class="d-flex align-items-center gap-2">
              <div class="user-avatar">${escapeHtml(initials)}</div>
              <div class="topbar-user-meta lh-sm">
                <div class="fw-semibold small">${escapeHtml(user.name)}</div>
                <div>${roleBadge(user.role)}</div>
              </div>
            </div>
            <button type="button" class="btn btn-outline-secondary btn-sm d-none d-md-inline-flex align-items-center gap-1" id="topbarLogoutBtn">
              <i class="bi bi-box-arrow-right"></i> Logout
            </button>
          </div>
        </header>
      `;
    }

    const footerMount = document.getElementById("footerMount");
    if (footerMount) {
      footerMount.innerHTML = `
        <footer class="ig-footer">
          <span>InvoiceGuard v1.0 — Verification &amp; approval workflow support tool (no bank payment processing).</span>
          <span>Academic DevOps Project • REST API Connected</span>
        </footer>
      `;
    }

    const sidebar = document.getElementById("igSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const mobileBtn = document.getElementById("mobileMenuBtn");
    const toggle = () => {
      sidebar?.classList.toggle("open");
      backdrop?.classList.toggle("show");
    };
    mobileBtn?.addEventListener("click", toggle);
    backdrop?.addEventListener("click", toggle);

    document.getElementById("sidebarLogoutBtn")?.addEventListener("click", () => window.IG_AUTH.logout());
    document.getElementById("topbarLogoutBtn")?.addEventListener("click", () => window.IG_AUTH.logout());

    const params = new URLSearchParams(window.location.search);
    if (params.get("denied") === "1") {
      showToast("You do not have permission to access that page.", "warning", "Access Restricted");
    }
  }

  window.IG_UI = {
    escapeHtml,
    formatCurrency,
    formatDate,
    formatDateTime,
    statusBadge,
    roleBadge,
    showToast,
    showConfirmModal,
    renderAppShell,
  };
})();
