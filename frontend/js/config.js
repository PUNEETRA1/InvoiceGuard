/**
 * InvoiceGuard Frontend API Configuration.
 *
 * Local development (separate frontend server on port 5500 / 8080 / 3000):
 *   Uses http://127.0.0.1:5000/api/v1
 *
 * Production / Docker deployment (served through Nginx reverse proxy):
 *   Uses relative path /api/v1
 */
(function () {
  const host = window.location.hostname;
  const port = window.location.port;

  const isLocalDev =
    (host === "127.0.0.1" || host === "localhost") &&
    ["5500", "5501", "3000", "5173"].includes(port);

  const apiBaseUrl = isLocalDev
    ? "http://127.0.0.1:5000/api/v1"
    : "/api/v1";

  window.IG_CONFIG = {
    API_BASE_URL: apiBaseUrl,
    APP_NAME: "InvoiceGuard",
    VERSION: "1.0.0",
    TOKEN_STORAGE_KEY: "ig_access_token",
    USER_STORAGE_KEY: "ig_current_user",
    PERMISSIONS_STORAGE_KEY: "ig_permissions",
  };
})();
