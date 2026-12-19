# InvoiceGuard — Enterprise Invoice Verification and Approval System using DevOps Tools

## 1. Introduction

**InvoiceGuard** is a full-stack enterprise web application built by a three-member Computer Science engineering team as an open-ended DevOps Laboratory project. It demonstrates clean separation between frontend and backend services, real REST API communication, automated invoice verification, role-based approval workflows, automated testing with Pytest, containerization with Docker & Docker Compose, reverse proxying with Nginx, and CI/CD automation with GitHub, Jenkins, and Docker Hub.

> **Important Disclaimer:** InvoiceGuard is a verification and workflow support tool for academic demonstration. It does **not** guarantee external invoice or supplier authenticity, GSTIN checks validate structural format only (not government registration), supplier checks verify internal database records only, and marking an invoice as **Paid** creates a demonstration record only — no real bank payments are processed.

---

## 2. Problem Statement

Large organizations receive hundreds or thousands of supplier invoices across branches. Manual verification leads to:
- Duplicate invoice submissions and accidental double payments.
- Incorrect arithmetic, subtotal, or GST/tax calculations.
- Unregistered or inactive supplier records.
- Missing mandatory invoice details.
- Fraudulent or suspicious billing patterns.
- Delayed approval cycles and poor audit traceability.

---

## 3. Objectives

1. Automate invoice validation, duplicate detection, and Decimal-accurate amount verification.
2. Enforce role-based access control (RBAC) and segregation of duties at the backend API level.
3. Provide real-time dashboards, reports, CSV export, and immutable audit logs backed strictly by SQLite.
4. Strictly decouple `frontend/` and `backend/` into independently runnable and containerizable applications.
5. Implement a complete DevOps workflow using Git, GitHub, Pytest, Jenkins, Docker, Docker Hub, Docker Compose, and Nginx.

---

## 4. Proposed Solution

InvoiceGuard accepts invoices with multiple line items and optional PDF/PNG/JPEG attachments. Every submission passes through a server-side verification engine that runs:
1. **Required Field Validation**
2. **Supplier Registry Verification** (checks internal database status)
3. **Duplicate Invoice Detection** (case-insensitive, trimmed, normalized comparison per supplier + database unique constraint)
4. **Amount & Decimal Verification** (`ROUND_HALF_UP` to 2 decimal places vs submitted totals)
5. **GST Tax Rate Advisory** (flags non-standard slabs outside 0%, 5%, 12%, 18%, 28% as warnings)

Valid invoices enter **Pending Approval**; failed checks move to **Needs Review**. Approvers can approve, reject (with mandatory reason), or perform a documented manual override (duplicate failures cannot be overridden).

---

## 5. Features

- JWT authentication with password hashing, token revocation on logout, and login rate limiting.
- Role-based dashboards for **Admin**, **Finance Employee**, and **Approver / Manager**.
- Supplier registry management (add, edit, activate/deactivate, search, filter, invoice history, GSTIN format check).
- Multi-line invoice creation with optional PDF/PNG/JPEG document attachment (magic-byte validated).
- Automatic duplicate detection with separate `duplicate_attempts` audit records and `409 Conflict` handling.
- Approval workflow with self-approval prevention and manual override logging.
- Live Chart.js dashboard charts (status distribution doughnut, monthly submission bar chart, supplier value chart).
- Date-filtered reports with CSV export.
- Read-only Admin audit log trail with filtering and pagination.

---

## 6. Technologies Used

| Layer | Technologies |
|-------|--------------|
| **Frontend** | HTML5, CSS3, Vanilla JavaScript, Bootstrap 5, Bootstrap Icons, Chart.js |
| **Backend** | Python, Flask, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS, Werkzeug, Gunicorn |
| **Database** | SQLite (with foreign keys & composite unique constraint) |
| **Testing** | Pytest (isolated temporary SQLite test database) |
| **DevOps** | Git, GitHub, Jenkins (`Jenkinsfile`), Docker, Docker Compose, Docker Hub, Nginx |

---

## 7. Architecture

```text
[ Browser ]
    |
    +--> Local Dev: http://127.0.0.1:5500 (Frontend Static Server)
    |                   |
    |                   v  Fetch API (CORS + JWT)
    |               http://127.0.0.1:5000/api/v1 (Flask Dev Server)
    |
    +--> Production / Docker: http://localhost:8080
                        |
                        v
               [ Nginx Frontend Container ]
                 - Serves static HTML/CSS/JS/assets
                 - Security headers & 6 MB upload limit
                 - Proxies /api/* -> http://backend:5000
                        |
                        v (Docker bridge network)
               [ Gunicorn + Flask Backend Container ]
                 - SQLite DB volume: /app/data/invoiceguard.db
                 - Uploads volume:   /app/uploads
```

---

## 8. Folder Structure

```text
InvoiceGuard/
├── frontend/                  # Frontend ONLY (HTML, CSS, JS, assets, Nginx)
│   ├── index.html
│   ├── login.html
│   ├── dashboard.html
│   ├── suppliers.html
│   ├── add-supplier.html
│   ├── invoices.html
│   ├── add-invoice.html
│   ├── invoice-details.html
│   ├── approvals.html
│   ├── reports.html
│   ├── users.html
│   ├── audit-logs.html
│   ├── css/ (style.css, dashboard.css, forms.css, responsive.css)
│   ├── js/  (config.js, api.js, auth.js, ui.js, dashboard.js, suppliers.js,
│   │         invoices.js, verification.js, approvals.js, reports.js, users.js, audit-logs.js)
│   ├── assets/logo.svg
│   ├── Dockerfile
│   ├── nginx.conf
│   └── .dockerignore
├── backend/                   # Backend ONLY (Flask, SQLAlchemy, Pytest, Gunicorn)
│   ├── app/
│   │   ├── __init__.py
│   │   ├── models/            # User, Supplier, Invoice, InvoiceItem, VerificationResult,
│   │   │                      # Approval, AuditLog, DuplicateAttempt, SystemSetting
│   │   ├── routes/            # REST API blueprints under /api/v1/
│   │   ├── services/          # verification, duplicate_detection, invoice, approval, report
│   │   └── utils/             # decorators, validators, file_handler
│   ├── tests/                 # Pytest suite (isolated temp DB)
│   ├── uploads/
│   ├── instance/
│   ├── config.py
│   ├── run.py
│   ├── seed_demo.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .dockerignore
├── docker-compose.yml
├── Jenkinsfile
├── .gitignore
├── .env.example
└── README.md
```

---

## 9. Database Design

- **`users`**: `id`, `name`, `email` (unique), `password_hash`, `role`, `is_active`, `created_at`
- **`suppliers`**: `id`, `supplier_code` (unique), `supplier_name`, `company_name`, `email`, `phone`, `address`, `gstin`, `is_active`, `created_at`, `updated_at`
- **`invoices`**: `id`, `invoice_number`, `normalized_invoice_number`, `supplier_id` (FK), `invoice_date`, `due_date`, `currency`, `description`, `subtotal`, `tax_amount`, `grand_total`, `submitted_subtotal`, `submitted_tax_amount`, `submitted_grand_total`, `status`, `attachment_path`, `attachment_original_name`, `created_by` (FK), `created_at`, `updated_at`
  - Unique constraint: `(supplier_id, normalized_invoice_number)`
- **`invoice_items`**: `id`, `invoice_id` (FK), `description`, `quantity`, `unit_price`, `tax_rate`, `taxable_amount`, `tax_amount`, `total_amount`
- **`verification_results`**: `id`, `invoice_id` (FK), `check_type`, `result_status`, `message`, `checked_at`
- **`approvals`**: `id`, `invoice_id` (FK), `approver_id` (FK), `decision`, `comments`, `is_override`, `previous_status`, `created_at`
- **`audit_logs`**: `id`, `user_id` (FK), `user_name`, `action`, `entity_type`, `entity_id`, `description`, `created_at`
- **`duplicate_attempts`**: `id`, `supplier_id` (FK), `submitted_invoice_number`, `normalized_invoice_number`, `existing_invoice_id` (FK), `submitted_amount`, `attempted_by` (FK), `attempted_at`
- **`system_settings`**: `key` (PK), `value`, `updated_at`

---

## 10. REST API Documentation (Prefix: `/api/v1`)

| Group | Method | Endpoint | Access | Description |
|-------|--------|----------|--------|-------------|
| Health | GET | `/health` | Public | Container/service health check |
| Auth | POST | `/auth/login` | Public | Authenticate and receive JWT token |
| Auth | GET | `/auth/me` | Authenticated | Current user profile & permissions |
| Auth | POST | `/auth/logout` | Authenticated | Revoke token & log audit event |
| Users | GET/POST | `/users` | Admin | List or create users |
| Users | PUT | `/users/{id}` | Admin | Update user role/status/password |
| Users | PUT | `/users/settings` | Admin | Toggle finance supplier creation policy |
| Suppliers | GET | `/suppliers` | Authenticated | Search/filter suppliers (paginated) |
| Suppliers | POST | `/suppliers` | Admin / Finance* | Register supplier (*policy controlled) |
| Suppliers | GET | `/suppliers/{id}` | Authenticated | Supplier details + invoice history |
| Suppliers | PUT | `/suppliers/{id}` | Admin | Update supplier |
| Suppliers | PATCH | `/suppliers/{id}/status` | Admin | Activate/deactivate supplier |
| Invoices | GET | `/invoices` | Authenticated | Search/filter/paginate invoices |
| Invoices | POST | `/invoices` | Admin / Finance | Create invoice (JSON or multipart) |
| Invoices | GET | `/invoices/{id}` | Authenticated | Full invoice + items + checks + history |
| Invoices | PUT | `/invoices/{id}` | Admin / Finance | Update Draft / Needs Review invoice |
| Invoices | POST | `/invoices/{id}/submit` | Admin / Finance | Submit & trigger verification engine |
| Invoices | GET/POST | `/invoices/{id}/attachment` | Authenticated | Download / upload invoice document |
| Verification | POST | `/invoices/{id}/verify` | Authenticated | Re-run all verification checks |
| Verification | GET | `/invoices/{id}/verification` | Authenticated | Retrieve stored verification results |
| Approvals | GET | `/approvals/pending` | Admin / Approver | List Pending Approval & Needs Review |
| Approvals | GET | `/approvals/history` | Authenticated | Recent approval decisions |
| Approvals | POST | `/invoices/{id}/approve` | Admin / Approver | Approve (or documented override) |
| Approvals | POST | `/invoices/{id}/reject` | Admin / Approver | Reject with mandatory reason |
| Approvals | POST | `/invoices/{id}/mark-paid` | Admin | Mark Approved invoice Paid (demo only) |
| Reports | GET | `/reports/dashboard` | Authenticated | KPIs, breakdowns, recent activity |
| Reports | GET | `/reports/invoices` | Authenticated | Filtered report JSON or `?format=csv` |
| Reports | GET | `/reports/monthly` | Authenticated | Monthly count & value trends |
| Audit | GET | `/audit-logs` | Admin | Read-only filterable audit logs |

---

## 11. User Roles

- **Admin**: Full dashboard, user management, policy toggle, suppliers CRUD/status, view all invoices, reports, audit logs, and mark approved invoices as Paid (demo).
- **Finance Employee**: Own invoice dashboard, register suppliers (if allowed by Admin), create/upload/submit invoices, track verification results and history.
- **Approver / Manager**: Pending approval queue, inspect verification details, approve/reject invoices (cannot approve own submissions), documented override for non-duplicate issues, view history.

---

## 12. Local Installation & Startup (Windows 11 PowerShell)

### Start Backend (`http://127.0.0.1:5000`)

```powershell
cd InvoiceGuard\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python seed_demo.py
python run.py
```

### Start Frontend (`http://127.0.0.1:5500`) — in a second PowerShell window

```powershell
cd InvoiceGuard\frontend
python -m http.server 5500 --bind 127.0.0.1
```

Then open `http://127.0.0.1:5500/login.html` in your browser.

---

## 13. Demo Login Credentials (Local Academic Use Only)

Created **only** when running `python seed_demo.py` or `flask --app run seed-demo` in development:

| Role | Email | Password |
|------|-------|----------|
| **Admin** | `admin@invoiceguard.local` | `Admin@123` |
| **Finance Employee** | `finance@invoiceguard.local` | `Finance@123` |
| **Approver / Manager** | `approver@invoiceguard.local` | `Approver@123` |

> Never run demo seeding in production environments.

---

## 14. Automated Testing (Pytest)

```powershell
cd InvoiceGuard\backend
.\.venv\Scripts\python.exe -m pytest -v
```

Tests run against an isolated temporary SQLite database and never modify `instance/invoiceguard.db`.

---

## 15. Docker & Docker Compose Deployment

Copy `.env.example` to `.env` and update secrets before starting:

```powershell
cd InvoiceGuard
Copy-Item .env.example .env
# Edit .env to set strong SECRET_KEY, JWT_SECRET_KEY, and DOCKERHUB_USERNAME
docker compose up -d --build
docker compose ps
```

Check health:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/v1/health
```

Open the application at: `http://localhost:8080`

Seed demo data inside the running backend container (optional academic demo):

```powershell
docker compose exec backend flask --app run seed-demo
```

Stop containers (persistent named volumes `invoiceguard_db_data` and `invoiceguard_uploads_data` keep your database and uploads intact):

```powershell
docker compose down
```

View logs:

```powershell
docker compose logs -f
```

---

## 16. Git & GitHub Workflow

```powershell
cd InvoiceGuard
git init
git add .
git commit -m "Initial commit: InvoiceGuard full-stack app and DevOps pipeline"
git branch -M main
git remote add origin https://github.com/<your-username>/InvoiceGuard.git
git push -u origin main
```

### GitHub Webhook Configuration for Jenkins
1. Open your GitHub repository → **Settings → Webhooks → Add webhook**.
2. Set **Payload URL** to `http://<jenkins-host>:8080/github-webhook/`.
3. Set **Content type** to `application/json`.
4. Choose **Just the push event** and save.
5. In Jenkins job settings, enable **GitHub hook trigger for GITScm polling**.

---

## 17. Jenkins CI/CD & Docker Hub Setup

1. Install Jenkins plugins: **Pipeline**, **Git**, **Docker Pipeline**, **Credentials Binding**.
2. Go to **Manage Jenkins → Credentials → System → Global credentials → Add Credentials**:
   - Kind: **Username with password**
   - ID: `dockerhub-credentials`
   - Username/Password: Your Docker Hub username and access token.
3. Create a **Pipeline** job pointing to your GitHub repo (`Jenkinsfile` at repo root).
4. Add a build parameter `DOCKERHUB_USERNAME` with your Docker Hub username.
5. The `Jenkinsfile` runs all 7 stages automatically on Linux or Windows agents:
   1. Checkout
   2. Backend Dependency Installation
   3. Automated Testing (`pytest`)
   4. Frontend Validation (`node --check` & required HTML verification)
   5. Docker Build (`backend` & `frontend` images)
   6. Docker Hub Push (when `DOCKERHUB_USERNAME` is configured)
   7. Deployment (`docker compose up -d --build` + live health checks)

---

## 18. Three-Member Team Division

| Member | Role | Responsibilities |
|--------|------|------------------|
| **Member 1** | Application Developer & GitHub | Frontend pages/UI, Flask REST API, SQLAlchemy models, verification engine, approval workflow, Git branches & commits. |
| **Member 2** | Jenkins & CI/CD Engineer | Jenkins setup, GitHub webhook integration, `Jenkinsfile` pipeline maintenance, Pytest CI gate, demonstrating pass/fail builds. |
| **Member 3** | Docker & Deployment Engineer | `frontend/Dockerfile`, `backend/Dockerfile`, `nginx.conf`, `docker-compose.yml`, Docker Hub pushes, persistent volume & health demos. |
