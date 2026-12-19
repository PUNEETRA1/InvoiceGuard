/**
 * Admin user management & policy settings controller (users.html).
 */
(function () {
  let userModal = null;
  let currentAdmin = null;

  async function initUsersPage() {
    currentAdmin = window.IG_AUTH.requireAuth(["admin"]);
    if (!currentAdmin) return;

    window.IG_UI.renderAppShell({
      activePage: "users",
      title: "User Management",
      subtitle: "Manage user accounts, role permissions, and supplier registration policy",
    });

    userModal = new bootstrap.Modal(document.getElementById("userModal"));

    document.getElementById("openAddUserBtn")?.addEventListener("click", () => {
      document.getElementById("userModalTitle").textContent = "Create New User";
      document.getElementById("userIdInput").value = "";
      document.getElementById("userForm").reset();
      document.getElementById("userPasswordInput").required = true;
      document.getElementById("userEmailInput").disabled = false;
      document.getElementById("passwordHelpText").textContent = "Minimum 6 characters.";
      userModal.show();
    });

    document.getElementById("financeSupplierToggle")?.addEventListener("change", async (e) => {
      try {
        const res = await window.IG_API.put("/users/settings", {
          allow_finance_supplier_create: e.target.checked,
        });
        const perms = { can_finance_create_supplier: res.settings.allow_finance_supplier_create };
        sessionStorage.setItem(window.IG_CONFIG.PERMISSIONS_STORAGE_KEY, JSON.stringify(perms));
        window.IG_UI.showToast("Supplier registration policy updated.", "success");
      } catch (err) {
        window.IG_UI.showToast(err.message, "error");
        e.target.checked = !e.target.checked;
      }
    });

    document.getElementById("userForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("userIdInput").value;
      const payload = {
        name: document.getElementById("userNameInput").value.trim(),
        role: document.getElementById("userRoleInput").value,
        is_active: document.getElementById("userActiveInput").checked,
      };
      const pwd = document.getElementById("userPasswordInput").value;
      if (pwd) payload.password = pwd;
      if (!id) payload.email = document.getElementById("userEmailInput").value.trim();

      try {
        if (id) {
          await window.IG_API.put(`/users/${id}`, payload);
          window.IG_UI.showToast("User updated.", "success");
        } else {
          await window.IG_API.post("/users", payload);
          window.IG_UI.showToast("User created.", "success");
        }
        userModal.hide();
        fetchUsers();
      } catch (err) {
        const msg = err.payload?.details?.join(" ") || err.message;
        window.IG_UI.showToast(msg, "error");
      }
    });

    document.getElementById("userSearchInput")?.addEventListener("input", fetchUsers);
    document.getElementById("userRoleFilter")?.addEventListener("change", fetchUsers);

    fetchUsers();
  }

  async function fetchUsers() {
    const tbody = document.getElementById("usersTableBody");
    try {
      const data = await window.IG_API.get("/users", {
        search: document.getElementById("userSearchInput")?.value.trim(),
        role: document.getElementById("userRoleFilter")?.value,
      });

      const toggle = document.getElementById("financeSupplierToggle");
      if (toggle && data.settings) {
        toggle.checked = Boolean(data.settings.allow_finance_supplier_create);
      }

      const list = data.users || [];
      if (!list.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">No users found.</td></tr>`;
        return;
      }

      tbody.innerHTML = list
        .map(
          (u) => `
        <tr>
          <td class="fw-semibold">${window.IG_UI.escapeHtml(u.name)} ${u.id === currentAdmin.id ? '<span class="badge bg-light text-muted border ms-1">You</span>' : ""}</td>
          <td class="text-mono small">${window.IG_UI.escapeHtml(u.email)}</td>
          <td>${window.IG_UI.roleBadge(u.role)}</td>
          <td>${window.IG_UI.statusBadge(u.is_active ? "Active" : "Inactive")}</td>
          <td class="small text-muted">${window.IG_UI.formatDate(u.created_at)}</td>
          <td class="text-end">
            <button class="btn btn-sm btn-outline-primary" data-edit="${u.id}"><i class="bi bi-pencil me-1"></i>Edit</button>
          </td>
        </tr>
      `
        )
        .join("");

      tbody.querySelectorAll("[data-edit]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const u = list.find((item) => String(item.id) === btn.dataset.edit);
          if (!u) return;
          document.getElementById("userModalTitle").textContent = `Edit ${u.name}`;
          document.getElementById("userIdInput").value = u.id;
          document.getElementById("userNameInput").value = u.name;
          document.getElementById("userEmailInput").value = u.email;
          document.getElementById("userEmailInput").disabled = true;
          document.getElementById("userRoleInput").value = u.role;
          document.getElementById("userActiveInput").checked = u.is_active;
          document.getElementById("userPasswordInput").value = "";
          document.getElementById("userPasswordInput").required = false;
          document.getElementById("passwordHelpText").textContent = "Leave blank to keep existing password.";
          userModal.show();
        })
      );
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-danger py-4">${window.IG_UI.escapeHtml(err.message)}</td></tr>`;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("usersTableBody")) initUsersPage();
  });
})();
