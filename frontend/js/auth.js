/**
 * Authentication & sessionStorage helper for InvoiceGuard frontend.
 */
(function () {
  const { TOKEN_STORAGE_KEY, USER_STORAGE_KEY, PERMISSIONS_STORAGE_KEY } = window.IG_CONFIG;

  function getToken() {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY);
  }

  function getCurrentUser() {
    try {
      const raw = sessionStorage.getItem(USER_STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function getPermissions() {
    try {
      const raw = sessionStorage.getItem(PERMISSIONS_STORAGE_KEY);
      return raw ? JSON.parse(raw) : { can_finance_create_supplier: true };
    } catch (_) {
      return { can_finance_create_supplier: true };
    }
  }

  function saveSession(token, user, permissions) {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
    if (permissions) {
      sessionStorage.setItem(PERMISSIONS_STORAGE_KEY, JSON.stringify(permissions));
    }
  }

  function clearSession() {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    sessionStorage.removeItem(USER_STORAGE_KEY);
    sessionStorage.removeItem(PERMISSIONS_STORAGE_KEY);
  }

  function requireAuth(allowedRoles) {
    const token = getToken();
    const user = getCurrentUser();
    if (!token || !user) {
      window.location.href = "login.html";
      return null;
    }
    if (Array.isArray(allowedRoles) && allowedRoles.length > 0 && !allowedRoles.includes(user.role)) {
      window.location.href = "dashboard.html?denied=1";
      return null;
    }
    return user;
  }

  async function refreshSession() {
    if (!getToken()) return null;
    try {
      const data = await window.IG_API.get("/auth/me");
      sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(data.user));
      if (data.permissions) {
        sessionStorage.setItem(PERMISSIONS_STORAGE_KEY, JSON.stringify(data.permissions));
      }
      return data.user;
    } catch (_) {
      return null;
    }
  }

  async function logout() {
    try {
      await window.IG_API.post("/auth/logout");
    } catch (_) {
      // Clear local session even if backend token already expired
    }
    clearSession();
    window.location.href = "login.html";
  }

  function initLoginPage() {
    const form = document.getElementById("loginForm");
    if (!form) return;

    if (getToken() && getCurrentUser()) {
      window.location.href = "dashboard.html";
      return;
    }

    const params = new URLSearchParams(window.location.search);
    const alertBox = document.getElementById("loginAlert");
    if (params.get("expired") === "1" && alertBox) {
      alertBox.className = "alert alert-warning small";
      alertBox.textContent = "Your session expired. Please sign in again.";
      alertBox.classList.remove("d-none");
    }

    document.querySelectorAll("[data-demo-email]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.getElementById("emailInput").value = btn.dataset.demoEmail;
        document.getElementById("passwordInput").value = btn.dataset.demoPassword;
      });
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = document.getElementById("emailInput").value.trim();
      const password = document.getElementById("passwordInput").value;
      const submitBtn = document.getElementById("loginSubmitBtn");

      if (alertBox) alertBox.classList.add("d-none");
      submitBtn.disabled = true;
      submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Signing in...`;

      try {
        const res = await window.IG_API.post("/auth/login", { email, password });
        saveSession(res.access_token, res.user, res.permissions);
        window.location.href = "dashboard.html";
      } catch (err) {
        if (alertBox) {
          alertBox.className = "alert alert-danger small";
          alertBox.textContent = err.message || "Invalid email or password.";
          alertBox.classList.remove("d-none");
        }
        submitBtn.disabled = false;
        submitBtn.innerHTML = `<i class="bi bi-box-arrow-in-right me-2"></i>Sign In`;
      }
    });
  }

  window.IG_AUTH = {
    getToken,
    getCurrentUser,
    getPermissions,
    saveSession,
    clearSession,
    requireAuth,
    refreshSession,
    logout,
    initLoginPage,
  };

  document.addEventListener("DOMContentLoaded", initLoginPage);
})();
