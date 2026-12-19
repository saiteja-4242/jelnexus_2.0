# JalNexus – Smart Water Shortage Support & Distribution System

A modern, role-based water-management web application built with **Python**, **Streamlit**, **SQLite**, **Plotly**, and **bcrypt**.

> **Tagline:** *Connecting Available Water Resources to the People Who Need Them Most.*
>
> **Prototype & Demo Notice:** JalNexus runs on local SQLite storage with clearly labelled demo water-source records. It is a **planning and decision-support prototype** — not live municipal data, GPS tracking, SMS/OTP delivery, laboratory water-quality testing, or automatic tanker dispatch.

---

## Architecture & Modules

```text
app.py                         # Main router, DB init, RBAC dispatch
jalnexus/
  config.py                    # Constants, paths, demo notices
  db.py                        # Safe SQLite migration & relational CRUD
  auth.py                      # Salted bcrypt hashing, RBAC guards, validation
  matching.py                  # Verified water-source matching engine
  i18n.py                      # English / Telugu (తెలుగు) UI strings
  styles.py                    # Modern SaaS responsive design system
  ui_helpers.py                # Branded sidebar shell, flash messages, notifications
  views/
    landing.py                 # Public SaaS landing page + contact form
    auth_pages.py              # Citizen Sign Up & Role-Based Login
    citizen.py                 # Private Citizen Portal (EN/TE toggle)
    authority.py               # Authority Officer Console + Plotly Analytics
    admin.py                   # Higher Authority / District Oversight & Approvals
```

---

## Key Portals & Capabilities

1. **Public SaaS Landing Page** — Navbar, hero section with custom water-network visual, live SQLite prototype stats (no fake numbers), Problem & Solution, How It Works, Key Features, Citizen/Authority Benefits, Honesty Comparison, working Contact form, and footer.
2. **Citizen Portal (Private RBAC)** — Registration & login (bcrypt), Overview KPIs, Submit Complaint with duplicate & high-demand checks and unique Ticket ID (`JN-XXX`), private Ticket Tracker, My Complaints history with filters, Nearby Source Suggestions + Plotly chart, Profile & Password management.
3. **Authority Officer Dashboard** — Overview KPIs, Complaint Management (search, area/date/status filters, transparent priority scoring, >24h delay flag, remarks & CSV export), Water Source Management (Add / Edit / Verify / Confirmation-guarded Delete), Smart Source Matching + Allocation Proposal submission, and Plotly Analytics (area-wise, status donut, demand vs supply, daily/weekly trends).
4. **Higher Authority / Admin Dashboard** — District Overview, Area-wise Shortage Insights & risk levels, Allocation Proposal Approval/Rejection workflow with remarks, Officer Activity Audit Log, Read-only Oversight + CSV exports, and User & Role Directory (never exposes password hashes).

---

## Safe Database Migration

Existing legacy `reports` and `sources` tables inside `jalnexus.db` are **never deleted or overwritten**. On startup, `init_db()` creates normalized relational tables (`users`, `complaints`, `complaint_history`, `water_sources`, `allocation_proposals`, `notifications`, `activity_logs`, `contact_messages`) and migrates existing rows idempotently using `legacy_report_id` and `legacy_source_id`.

---

## Authentication & Security Notes

- Passwords are stored strictly as **salted bcrypt hashes** in SQLite.
- Zero real passwords or secrets are hardcoded in source code.
- On first run, local prototype accounts (Citizen, Authority Officer, Higher Authority) are bootstrapped using environment variables if set (`JALNEXUS_DEMO_CITIZEN_PASSWORD`, `JALNEXUS_DEMO_OFFICER_PASSWORD`, `JALNEXUS_DEMO_ADMIN_PASSWORD`), or randomly generated local passwords written only to the **gitignored** file `.streamlit/demo_credentials.json`.
- **RBAC isolation:** Citizens cannot open Officer or Admin pages or view other citizens' tickets. Officers cannot open Higher Authority pages.
- **Production checklist (not yet implemented):** HTTPS reverse proxy, PostgreSQL, SMS/OTP verification, email notifications, SSO/MFA, server-side signed session cookies, external secrets manager, rate limiting across workers, live GPS/GIS & lab sensor APIs.

---

## Setup & Run Locally

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

Open `http://localhost:8501`.

### Mobile / Same Wi-Fi Demo (Trusted Network Only)
```bash
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```
Open `http://<YOUR_LAPTOP_IP>:8501` on your phone browser. Do **not** expose the dev server publicly without HTTPS and production authentication.
