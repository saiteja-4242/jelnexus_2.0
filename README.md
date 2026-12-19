# JalNexus – Smart Water Shortage Support & Distribution System

A hackathon prototype built with **Python**, **Streamlit**, and **SQLite** to help citizens report water shortages and help authorities review complaints against verified demo water sources.

> **Prototype & Demo Notice:** This application uses local SQLite storage and manually entered demo data. It is a **planning and decision-support tool** — not live municipal data, GPS tracking, laboratory water-quality testing, or automatic tanker dispatch.

---

## Features (5 Modules)

1. **Home Dashboard** – Overview of total/verified water sources, open/resolved reports, total usable verified demo capacity, >24h delay alert, and implemented vs. future scope summary.
2. **Citizen Portal** – Submit water shortage complaints with 10-digit mobile validation, urgency level, ticket ID (`JN-001`, etc.), duplicate open-report warning, high-quantity sanity warning, and a self-service status tracker.
3. **Authority Dashboard** – Masked mobile numbers, filter by status/area, sort by priority (delayed & urgent first), area-wise report chart, >24h SLA delay flag, and status updates with timestamped action history. *(Prototype mode: no login/authentication implemented yet.)*
4. **Water Sources** – Add and review demo water sources, view usable capacity (`min(available, max supply)`), duplicate name+location warning, and confirmation-guarded deletion.
5. **Nearby Source Finder** – Filters strictly to sources flagged as verified (demo flag), sorts by manually entered distance (KM), calculates suggested planning quantities, coverage percentage, remaining shortfall, and lists excluded sources with reasons.

---

## Implemented vs. Future Scope

| Implemented in Prototype | Future Scope (Not Yet Built) |
| --- | --- |
| Local SQLite persistence (`jalnexus.db`) | Live municipal / cloud database & APIs |
| Input validation & duplicate open-report warning | OTP / KYC citizen verification |
| Ticket ID generation & status lookup | Automated SMS / WhatsApp notifications |
| Masked phone numbers in dashboard table | Secure authority login & role-based access |
| Timestamped authority action history notes | Automated complaint escalation / SLA alerts |
| Manual >24h delay flag | Real-time IoT water-level sensors |
| Manual distance sorting & verified-flag filtering | GPS routing, maps & lab water-quality testing |
| Planning-level quantity & shortfall calculation | Automatic tanker dispatch |

---

## Setup & Run Locally

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the app
```bash
python -m streamlit run app.py
```

The app opens in your browser at `http://localhost:8501`.

### 3. Demo on a Phone (Same Wi-Fi / LAN)
Run Streamlit bound to your local network:
```bash
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```
Then open `http://<YOUR_LAPTOP_IP>:8501` on your phone (same Wi-Fi).

> **Security Note:** This dev server has no authentication or HTTPS. Use it only on a trusted private/hackathon Wi-Fi network for demos — do **not** expose it publicly with real personal data.

---

## Android APK Status

Streamlit is a Python web server framework and cannot compile directly into a native Android APK. The practical wrapper approach is an Android WebView app pointing to a deployed HTTPS URL (or trusted LAN URL for a live demo).

If Android Studio / Android SDK are not installed on the build machine, use the mobile-friendly web UI directly (or deploy first to Streamlit Community Cloud and wrap that HTTPS URL with a WebView / TWA tool such as Android Studio WebView or Bubblewrap).

---

## Project Structure

- `app.py` – Main Streamlit application
- `.streamlit/config.toml` – Clean water-blue theme configuration
- `requirements.txt` – Python dependencies
- `.gitignore` – Excludes `jalnexus.db` (local data) and temporary files
- `jalnexus.db` – Local SQLite database (auto-created with demo sources if absent; **not committed to Git**)
