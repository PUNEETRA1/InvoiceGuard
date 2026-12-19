/**
 * Reports, analytics & CSV export controller (reports.html).
 */
(function () {
  let supplierChart = null;
  let monthlyValueChart = null;

  async function initReportsPage() {
    const user = window.IG_AUTH.requireAuth();
    if (!user) return;

    window.IG_UI.renderAppShell({
      activePage: "reports",
      title: "Reports & Analytics",
      subtitle: "Live database reports with date filtering and CSV export",
    });

    document.getElementById("reportFilterForm")?.addEventListener("submit", (e) => {
      e.preventDefault();
      loadReports();
    });
    document.getElementById("resetReportFiltersBtn")?.addEventListener("click", () => {
      document.getElementById("reportFilterForm").reset();
      loadReports();
    });
    document.getElementById("exportCsvBtn")?.addEventListener("click", async () => {
      try {
        await window.IG_API.download(
          "/reports/invoices",
          {
            format: "csv",
            status: document.getElementById("repStatus").value,
            start_date: document.getElementById("repStartDate").value,
            end_date: document.getElementById("repEndDate").value,
          },
          "invoiceguard_report.csv"
        );
        window.IG_UI.showToast("CSV report exported.", "success");
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
      }
    });

    await loadReports();
  }

  async function loadReports() {
    const start_date = document.getElementById("repStartDate")?.value;
    const end_date = document.getElementById("repEndDate")?.value;
    const status = document.getElementById("repStatus")?.value;

    try {
      const [summary, invReport] = await Promise.all([
        window.IG_API.get("/reports/dashboard", { start_date, end_date }),
        window.IG_API.get("/reports/invoices", { start_date, end_date, status }),
      ]);

      const k = summary.kpis;
      document.getElementById("repTotalInvoices").textContent = k.total_invoices;
      document.getElementById("repVerified").textContent = k.verified_invoices;
      document.getElementById("repDuplicates").textContent = k.duplicate_submissions;
      document.getElementById("repCalcErrors").textContent = k.calculation_errors;
      document.getElementById("repPending").textContent = k.pending_approvals;
      document.getElementById("repApproved").textContent = k.approved_invoices + (k.paid_invoices || 0);
      document.getElementById("repRejected").textContent = k.rejected_invoices;
      document.getElementById("repTotalValue").textContent = window.IG_UI.formatCurrency(invReport.total_value);

      renderSupplierChart(invReport.supplier_breakdown || []);
      renderMonthlyValueChart(summary.monthly_trends || []);
      renderReportTable(invReport.invoices || []);
    } catch (err) {
      window.IG_UI.showToast(err.message, "error");
    }
  }

  function renderSupplierChart(rows) {
    const canvas = document.getElementById("supplierValueChart");
    if (!canvas) return;
    if (supplierChart) supplierChart.destroy();
    if (!rows.length) {
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }

    supplierChart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: rows.map((r) => r.supplier_name),
        datasets: [
          {
            label: "Total Invoice Value (INR)",
            data: rows.map((r) => r.total_value),
            backgroundColor: "rgba(37, 99, 235, 0.85)",
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { x: { beginAtZero: true, grid: { color: "#f1f5f9" } } },
      },
    });
  }

  function renderMonthlyValueChart(trends) {
    const canvas = document.getElementById("monthlyValueChart");
    if (!canvas) return;
    if (monthlyValueChart) monthlyValueChart.destroy();
    if (!trends.length) {
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }

    monthlyValueChart = new Chart(canvas, {
      type: "line",
      data: {
        labels: trends.map((t) => t.month),
        datasets: [
          {
            label: "Invoice Value (INR)",
            data: trends.map((t) => t.total_value),
            borderColor: "#10b981",
            backgroundColor: "rgba(16, 185, 129, 0.14)",
            fill: true,
            tension: 0.35,
            pointRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { beginAtZero: true, grid: { color: "#f1f5f9" } } },
      },
    });
  }

  function renderReportTable(invoices) {
    const tbody = document.getElementById("reportInvoicesBody");
    if (!invoices.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center text-muted py-4">No invoices in the selected filter range.</td></tr>`;
      return;
    }
    tbody.innerHTML = invoices
      .map(
        (inv) => `
      <tr>
        <td><a href="invoice-details.html?id=${inv.id}" class="text-mono fw-semibold text-primary">${window.IG_UI.escapeHtml(inv.invoice_number)}</a></td>
        <td>${window.IG_UI.escapeHtml(inv.supplier_name || "—")}</td>
        <td>${window.IG_UI.formatDate(inv.invoice_date)}</td>
        <td class="text-end">${window.IG_UI.formatCurrency(inv.tax_amount, inv.currency)}</td>
        <td class="text-end fw-semibold">${window.IG_UI.formatCurrency(inv.grand_total, inv.currency)}</td>
        <td>${window.IG_UI.statusBadge(inv.verification_status)}</td>
        <td>${window.IG_UI.statusBadge(inv.status)}</td>
      </tr>
    `
      )
      .join("");
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("reportInvoicesBody")) initReportsPage();
  });
})();
