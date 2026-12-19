/**
 * Dashboard page controller — loads live KPIs, Chart.js visualizations, and recent activity.
 */
(function () {
  let statusChart = null;
  let monthlyChart = null;

  async function loadDashboard() {
    const user = window.IG_AUTH.requireAuth();
    if (!user) return;

    window.IG_UI.renderAppShell({
      activePage: "dashboard",
      title: "Executive Dashboard",
      subtitle: user.role === "finance" ? "Your submitted invoices and verification metrics" : "Real-time invoice verification & approval overview",
    });

    const quickAddBtn = document.getElementById("quickAddInvoiceBtn");
    if (quickAddBtn && user.role === "approver") quickAddBtn.classList.add("d-none");
    const quickApprovalsBtn = document.getElementById("quickApprovalsBtn");
    if (quickApprovalsBtn && user.role === "finance") quickApprovalsBtn.classList.add("d-none");

    try {
      const data = await window.IG_API.get("/reports/dashboard");
      renderKpis(data.kpis);
      renderStatusChart(data.status_breakdown);
      renderMonthlyChart(data.monthly_trends);
      renderRecentInvoices(data.recent_invoices);
      renderRecentActivity(data.recent_activity);
    } catch (err) {
      window.IG_UI.showToast(err.message || "Failed to load dashboard data.", "error");
    }
  }

  function renderKpis(kpis) {
    const set = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    set("kpiTotalInvoices", kpis.total_invoices);
    set("kpiVerifiedInvoices", kpis.verified_invoices);
    set("kpiDuplicates", kpis.duplicate_submissions);
    set("kpiNeedsReview", kpis.needs_review);
    set("kpiPendingApprovals", kpis.pending_approvals);
    set("kpiApprovedInvoices", kpis.approved_invoices + (kpis.paid_invoices || 0));
    set("kpiRejectedInvoices", kpis.rejected_invoices);
    set("kpiTotalValue", window.IG_UI.formatCurrency(kpis.total_invoice_value));
  }

  function renderStatusChart(breakdown) {
    const ctx = document.getElementById("statusPieChart");
    if (!ctx) return;

    const labels = Object.keys(breakdown).filter((k) => breakdown[k] > 0);
    const values = labels.map((k) => breakdown[k]);

    const colorMap = {
      Draft: "#94a3b8",
      Submitted: "#0284c7",
      "Needs Review": "#ea580c",
      "Pending Approval": "#f59e0b",
      Approved: "#10b981",
      Rejected: "#ef4444",
      Paid: "#7c3aed",
    };

    if (statusChart) statusChart.destroy();
    if (labels.length === 0) {
      ctx.parentElement.innerHTML = `<div class="empty-state"><i class="bi bi-pie-chart"></i>No invoices recorded yet.</div>`;
      return;
    }

    statusChart = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels,
        datasets: [
          {
            data: values,
            backgroundColor: labels.map((l) => colorMap[l] || "#2563eb"),
            borderWidth: 2,
            borderColor: "#ffffff",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, padding: 14, font: { size: 12 } } },
        },
      },
    });
  }

  function renderMonthlyChart(trends) {
    const ctx = document.getElementById("monthlyBarChart");
    if (!ctx) return;

    if (monthlyChart) monthlyChart.destroy();
    if (!trends || trends.length === 0) {
      ctx.parentElement.innerHTML = `<div class="empty-state"><i class="bi bi-bar-chart"></i>No monthly trend data yet.</div>`;
      return;
    }

    monthlyChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels: trends.map((t) => t.month),
        datasets: [
          {
            label: "Invoices Submitted",
            data: trends.map((t) => t.count),
            backgroundColor: "rgba(37, 99, 235, 0.85)",
            borderRadius: 6,
            maxBarThickness: 42,
          },
          {
            label: "Approved / Paid",
            data: trends.map((t) => t.approved_count),
            backgroundColor: "rgba(16, 185, 129, 0.85)",
            borderRadius: 6,
            maxBarThickness: 42,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#f1f5f9" } },
          x: { grid: { display: false } },
        },
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, padding: 14 } },
        },
      },
    });
  }

  function renderRecentInvoices(invoices) {
    const tbody = document.getElementById("recentInvoicesBody");
    if (!tbody) return;
    if (!invoices || invoices.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">No invoices found. Submit your first invoice to get started.</td></tr>`;
      return;
    }

    tbody.innerHTML = invoices
      .map(
        (inv) => `
      <tr>
        <td>
          <a href="invoice-details.html?id=${inv.id}" class="fw-semibold text-primary text-mono">${window.IG_UI.escapeHtml(inv.invoice_number)}</a>
        </td>
        <td>${window.IG_UI.escapeHtml(inv.supplier_name || "—")}</td>
        <td>${window.IG_UI.formatDate(inv.invoice_date)}</td>
        <td class="fw-semibold">${window.IG_UI.formatCurrency(inv.grand_total, inv.currency)}</td>
        <td>${window.IG_UI.statusBadge(inv.verification_status)}</td>
        <td>${window.IG_UI.statusBadge(inv.status)}</td>
      </tr>
    `
      )
      .join("");
  }

  function renderRecentActivity(activity) {
    const list = document.getElementById("recentActivityList");
    if (!list) return;
    if (!activity || activity.length === 0) {
      list.innerHTML = `<div class="empty-state py-4"><i class="bi bi-clock-history"></i>No recent activity.</div>`;
      return;
    }

    list.innerHTML = activity
      .map(
        (item) => `
      <div class="activity-item">
        <span class="activity-dot ${item.action.includes("DUPLICATE") || item.action.includes("REJECT") ? "bg-danger" : item.action.includes("APPROV") ? "bg-success" : ""}"></span>
        <div class="flex-grow-1 min-w-0">
          <div class="small fw-medium text-dark">${window.IG_UI.escapeHtml(item.description)}</div>
          <div class="text-muted" style="font-size:0.74rem;">
            ${window.IG_UI.escapeHtml(item.user_name || "System")} • ${window.IG_UI.formatDateTime(item.created_at)}
          </div>
        </div>
      </div>
    `
      )
      .join("");
  }

  document.addEventListener("DOMContentLoaded", loadDashboard);
})();
