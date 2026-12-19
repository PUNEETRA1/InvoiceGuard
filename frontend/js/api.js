/**
 * Centralized Fetch API wrapper for InvoiceGuard backend communication.
 */
(function () {
  const { API_BASE_URL, TOKEN_STORAGE_KEY } = window.IG_CONFIG;

  function getToken() {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY);
  }

  function buildUrl(path, params) {
    const cleanPath = path.startsWith("/") ? path : `/${path}`;
    const url = new URL(`${API_BASE_URL}${cleanPath}`, window.location.origin);
    if (params && typeof params === "object") {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
          url.searchParams.set(key, String(value));
        }
      });
    }
    return url.toString();
  }

  async function request(path, options = {}) {
    const { method = "GET", body, params, isFormData = false, rawResponse = false } = options;
    const headers = {};
    const token = getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    if (body && !isFormData) {
      headers["Content-Type"] = "application/json";
    }

    let response;
    try {
      response = await fetch(buildUrl(path, params), {
        method,
        headers,
        body: body ? (isFormData ? body : JSON.stringify(body)) : undefined,
      });
    } catch (networkErr) {
      const err = new Error(
        "Unable to reach the InvoiceGuard API server. Make sure the backend is running."
      );
      err.status = 0;
      throw err;
    }

    if (response.status === 401 && !path.includes("/auth/login")) {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
      sessionStorage.removeItem(window.IG_CONFIG.USER_STORAGE_KEY);
      if (!window.location.pathname.endsWith("login.html")) {
        window.location.href = "login.html?expired=1";
      }
      const err = new Error("Session expired. Please sign in again.");
      err.status = 401;
      throw err;
    }

    if (rawResponse) {
      if (!response.ok) {
        let msg = "Request failed.";
        try {
          const j = await response.json();
          msg = j.error || j.message || msg;
        } catch (_) {}
        const err = new Error(msg);
        err.status = response.status;
        throw err;
      }
      return response;
    }

    let data = {};
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await response.json();
    }

    if (!response.ok) {
      const err = new Error(data.message || data.error || `Request failed (${response.status})`);
      err.status = response.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  window.IG_API = {
    get: (path, params) => request(path, { method: "GET", params }),
    post: (path, body) => request(path, { method: "POST", body }),
    postForm: (path, formData) => request(path, { method: "POST", body: formData, isFormData: true }),
    put: (path, body) => request(path, { method: "PUT", body }),
    patch: (path, body) => request(path, { method: "PATCH", body }),
    download: async (path, params, fallbackFilename) => {
      const res = await request(path, { method: "GET", params, rawResponse: true });
      const blob = await res.blob();
      const disposition = res.headers.get("Content-Disposition") || "";
      let filename = fallbackFilename || "download";
      const match = disposition.match(/filename=([^;]+)/i);
      if (match && match[1]) {
        filename = match[1].replace(/["']/g, "").trim();
      }
      const link = document.createElement("a");
      const objectUrl = URL.createObjectURL(blob);
      link.href = objectUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(objectUrl);
    },
  };
})();
