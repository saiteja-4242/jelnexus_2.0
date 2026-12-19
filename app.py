from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DB = BASE_DIR / "jalnexus.db"
ALLOWED_TABLES = {"reports", "sources"}
TIME_FORMAT = "%d-%m-%Y %H:%M"

STATUS_OPTIONS = ["Pending", "In Progress", "Resolved"]
URGENCY_OPTIONS = ["Normal", "High", "Critical"]
ISSUE_OPTIONS = [
    "Water Shortage",
    "No Water Supply",
    "Low Water Pressure",
    "Pipeline Leakage",
    "Water Quality Concern",
]

st.set_page_config(
    page_title="JalNexus – Smart Water Support",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DEFAULT_SOURCES = [
    {
        "Name": "Demo Reservoir A",
        "Location": "Kukatpally",
        "Available Litres": 80000,
        "Max Supply Litres": 50000,
        "Quality Verified": True,
        "Distance KM": 5.0,
    },
    {
        "Name": "Demo Tank B",
        "Location": "Miyapur",
        "Available Litres": 60000,
        "Max Supply Litres": 40000,
        "Quality Verified": True,
        "Distance KM": 8.0,
    },
    {
        "Name": "Demo Source C",
        "Location": "Gachibowli",
        "Available Litres": 50000,
        "Max Supply Litres": 30000,
        "Quality Verified": False,
        "Distance KM": 3.0,
    },
]


def inject_mobile_css():
    st.markdown(
        """
        <style>
        /* Clean, responsive spacing for desktop & mobile */
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2.5rem;
            max-width: 1120px;
        }
        .jn-hero {
            background: linear-gradient(135deg, #0369A1 0%, #0284C7 60%, #0EA5E9 100%);
            color: #FFFFFF;
            padding: 1.15rem 1.35rem;
            border-radius: 14px;
            margin-bottom: 0.9rem;
            box-shadow: 0 4px 14px rgba(2, 132, 199, 0.18);
        }
        .jn-hero h1 {
            margin: 0;
            font-size: 1.75rem;
            line-height: 1.2;
            color: #FFFFFF;
        }
        .jn-hero p {
            margin: 0.3rem 0 0 0;
            font-size: 0.95rem;
            color: #E0F2FE;
        }
        .jn-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.18);
            color: #FFFFFF;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            margin-top: 0.5rem;
        }
        /* Card style for Streamlit metric blocks */
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.75rem 0.95rem;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
        }
        /* Larger touch targets for buttons */
        div.stButton > button, div.stFormSubmitButton > button {
            min-height: 44px;
            border-radius: 10px;
            font-weight: 600;
        }
        /* Compact pill-like horizontal navigation */
        div[role="radiogroup"][aria-label="Navigation"] {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            background: #EFF6FF;
            padding: 0.45rem;
            border-radius: 12px;
            border: 1px solid #BFDBFE;
            margin-bottom: 0.85rem;
        }
        div[role="radiogroup"][aria-label="Navigation"] > label {
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 8px;
            padding: 0.42rem 0.85rem;
            margin: 0 !important;
            min-height: 40px;
            display: flex;
            align-items: center;
        }
        div[role="radiogroup"][aria-label="Navigation"] > label:has(input:checked) {
            background: #0284C7;
            border-color: #0284C7;
            color: #FFFFFF;
        }
        div[role="radiogroup"][aria-label="Navigation"] > label:has(input:checked) p {
            color: #FFFFFF !important;
            font-weight: 600;
        }
        @media (max-width: 768px) {
            .block-container {
                padding-left: 0.8rem;
                padding-right: 0.8rem;
                padding-top: 0.75rem;
            }
            .jn-hero {
                padding: 0.95rem 1rem;
            }
            .jn-hero h1 {
                font-size: 1.4rem;
            }
            .jn-hero p {
                font-size: 0.85rem;
            }
            div[role="radiogroup"][aria-label="Navigation"] > label {
                flex: 1 1 auto;
                justify-content: center;
                font-size: 0.85rem;
                padding: 0.38rem 0.65rem;
            }
            div.stButton > button, div.stFormSubmitButton > button {
                width: 100%;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def connect_db():
    return sqlite3.connect(DB, timeout=10)


def validate_table(table):
    if table not in ALLOWED_TABLES:
        raise ValueError(f"Unsupported table: {table}")


def initialize_database():
    old_reports = st.session_state.get("reports", [])
    old_sources = st.session_state.get("sources", DEFAULT_SOURCES)

    with closing(connect_db()) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    data TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    data TEXT NOT NULL
                )
                """
            )

            report_count = conn.execute(
                "SELECT COUNT(*) FROM reports"
            ).fetchone()[0]
            source_count = conn.execute(
                "SELECT COUNT(*) FROM sources"
            ).fetchone()[0]

            # Seed only when the database table is completely empty
            if report_count == 0 and old_reports:
                for report in old_reports:
                    clean = {k: v for k, v in report.items() if k != "_id"}
                    conn.execute(
                        "INSERT INTO reports (data) VALUES (?)",
                        (json.dumps(clean),),
                    )

            if source_count == 0 and old_sources:
                for source in old_sources:
                    clean = {k: v for k, v in source.items() if k != "_id"}
                    conn.execute(
                        "INSERT INTO sources (data) VALUES (?)",
                        (json.dumps(clean),),
                    )


def load_records(table):
    validate_table(table)
    with closing(connect_db()) as conn:
        rows = conn.execute(
            f"SELECT id, data FROM {table} ORDER BY id"
        ).fetchall()

    records = []
    for record_id, data in rows:
        item = json.loads(data)
        item["_id"] = record_id
        records.append(item)
    return records


def add_record(table, data):
    validate_table(table)
    clean_data = {k: v for k, v in data.items() if k != "_id"}
    with closing(connect_db()) as conn:
        with conn:
            cur = conn.execute(
                f"INSERT INTO {table} (data) VALUES (?)",
                (json.dumps(clean_data),),
            )
            return cur.lastrowid


def update_report_status(report_id, status, note=""):
    now_str = datetime.now().strftime(TIME_FORMAT)
    with closing(connect_db()) as conn:
        with conn:
            row = conn.execute(
                "SELECT data FROM reports WHERE id = ?",
                (report_id,),
            ).fetchone()
            if not row:
                return False

            data = json.loads(row[0])
            data["Status"] = status
            data["Updated At"] = now_str

            history = data.get("History", [])
            if not isinstance(history, list):
                history = []
            history.append(
                {
                    "Status": status,
                    "Note": note.strip() or "Status updated",
                    "Time": now_str,
                }
            )
            data["History"] = history

            conn.execute(
                "UPDATE reports SET data = ? WHERE id = ?",
                (json.dumps(data), report_id),
            )
            return True


def delete_source(source_id):
    with closing(connect_db()) as conn:
        with conn:
            conn.execute(
                "DELETE FROM sources WHERE id = ?",
                (source_id,),
            )


def normalize_text(value):
    return " ".join(str(value or "").strip().split())


def format_ticket(report_id):
    return f"JN-{int(report_id):03d}"


def mask_mobile(mobile):
    digits = str(mobile or "").strip()
    if len(digits) >= 4:
        return f"******{digits[-4:]}"
    return "******"


def parse_timestamp(ts_str):
    if not ts_str:
        return None
    try:
        return datetime.strptime(str(ts_str).strip(), TIME_FORMAT)
    except ValueError:
        return None


def report_age_hours(report):
    created = parse_timestamp(report.get("Time"))
    if not created:
        return None
    return max(0.0, (datetime.now() - created).total_seconds() / 3600.0)


def is_delayed(report, threshold_hours=24):
    if report.get("Status", "Pending") == "Resolved":
        return False
    age = report_age_hours(report)
    return age is not None and age >= threshold_hours


def infer_urgency(report):
    explicit = report.get("Urgency")
    if explicit in URGENCY_OPTIONS:
        return explicit
    issue = report.get("Issue", "")
    if issue == "No Water Supply":
        return "Critical"
    if issue == "Water Quality Concern":
        return "High"
    return "Normal"


def urgency_rank(urgency):
    return {"Critical": 0, "High": 1, "Normal": 2}.get(urgency, 2)


def find_duplicate_reports(reports, mobile, area, issue):
    norm_area = normalize_text(area).lower()
    open_reports = [
        r for r in reports if r.get("Status", "Pending") != "Resolved"
    ]
    matches = []
    for r in open_reports:
        r_area = normalize_text(r.get("Area", "")).lower()
        r_mobile = str(r.get("Mobile", "")).strip()
        r_issue = r.get("Issue", "")
        same_person_area = r_mobile == mobile and r_area == norm_area
        same_area_issue = r_area == norm_area and r_issue == issue
        if same_person_area or same_area_issue:
            matches.append(r)
    return matches


def usable_source_litres(source):
    available = max(0, float(source.get("Available Litres", 0)))
    capacity = max(0, float(source.get("Max Supply Litres", 0)))
    return min(available, capacity)


def safe_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def set_flash(level, message):
    st.session_state["flash_message"] = (level, message)


def show_flash():
    flash = st.session_state.pop("flash_message", None)
    if not flash:
        return
    level, message = flash
    if level == "success":
        st.success(message)
    elif level == "warning":
        st.warning(message)
    elif level == "error":
        st.error(message)
    else:
        st.info(message)


# --- App Init ---
inject_mobile_css()
initialize_database()
st.session_state.reports = load_records("reports")
st.session_state.sources = load_records("sources")

reports = st.session_state.reports
sources = st.session_state.sources

# --- Header ---
st.markdown(
    """
    <div class="jn-hero">
        <h1>💧 JalNexus</h1>
        <p>Smart Water Shortage Support &amp; Distribution System</p>
        <span class="jn-badge">Hackathon Prototype • Local SQLite &amp; Demo Data</span>
    </div>
    """,
    unsafe_allow_html=True,
)

PAGES = [
    "Home",
    "Citizen Portal",
    "Authority Dashboard",
    "Water Sources",
    "Nearby Source Finder",
]

page = st.radio(
    "Navigation",
    PAGES,
    horizontal=True,
    label_visibility="collapsed",
)

show_flash()

# ==============================================================================
# HOME
# ==============================================================================
if page == "Home":
    st.subheader("Overview Dashboard")
    st.write(
        "Helping citizens report water shortages and helping authorities "
        "review requests against verified demo water sources."
    )

    verified_sources = [
        s for s in sources if s.get("Quality Verified", False)
    ]
    total_usable_verified = sum(
        usable_source_litres(s) for s in verified_sources
    )
    open_reports = [
        r for r in reports if r.get("Status", "Pending") != "Resolved"
    ]
    resolved_count = sum(
        r.get("Status", "Pending") == "Resolved" for r in reports
    )
    delayed_count = sum(is_delayed(r) for r in open_reports)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Water Sources", len(sources), f"{len(verified_sources)} verified")
    col2.metric("Shortage Reports", len(reports), f"{len(open_reports)} open")
    col3.metric("Resolved Reports", resolved_count)
    col4.metric(
        "Usable Verified (L)",
        f"{total_usable_verified:,.0f}",
        "Demo data",
    )

    if delayed_count > 0:
        st.warning(
            f"{delayed_count} open report(s) have been pending for over 24 hours. "
            "Review them in the Authority Dashboard."
        )

    st.info(
        "Demo Notice: Water source records and distances are manually entered demo "
        "data stored locally in SQLite. This prototype is a decision-support tool, "
        "not live municipal data or automatic tanker dispatch."
    )

    st.markdown("### Quick Guide")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            "**1. Citizen Portal**\n"
            "- Submit water shortage complaints with ticket IDs.\n"
            "- Basic duplicate check & demand sanity warning.\n"
            "- Track your own complaint status anytime."
        )
        st.markdown(
            "**2. Authority Dashboard**\n"
            "- View masked reports, filter by status/area, and sort by priority.\n"
            "- Update statuses with timestamped action notes.\n"
            "- Spot delayed open complaints (>24h)."
        )
    with c2:
        st.markdown(
            "**3. Water Sources**\n"
            "- Manage demo water sources and mark verification status.\n"
            "- Confirmation check before deleting a source."
        )
        st.markdown(
            "**4. Nearby Source Finder**\n"
            "- Ranks verified demo sources by manual distance (KM).\n"
            "- Calculates suggested litres & remaining shortfall.\n"
            "- Clearly lists excluded unverified sources."
        )

    with st.expander("Prototype Scope vs Future Scope (Technical Honesty)"):
        left, right = st.columns(2)
        with left:
            st.markdown("**Implemented in this Prototype**")
            st.markdown(
                "- Persistent local SQLite storage\n"
                "- Input validation & duplicate open-report warning\n"
                "- Ticket ID tracking (`JN-001`, etc.)\n"
                "- Masked phone display on Authority Dashboard\n"
                "- Timestamped authority action history notes\n"
                "- Manual >24h delay indicator\n"
                "- Verified-flag filtering & shortfall calculation"
            )
        with right:
            st.markdown("**Planned Future Scope (Not Yet Built)**")
            st.markdown(
                "- OTP / KYC citizen verification\n"
                "- Secure authority login & role-based access\n"
                "- GPS-based distance & live map routing\n"
                "- Laboratory water-quality testing integration\n"
                "- Automatic complaint escalation / SLA alerts\n"
                "- Real-time IoT tank sensors & tanker dispatch"
            )

# ==============================================================================
# CITIZEN PORTAL
# ==============================================================================
elif page == "Citizen Portal":
    st.subheader("📢 Citizen Water Complaint Portal")
    st.caption(
        "Prototype note: Demo mode without OTP/SMS verification. "
        "Please avoid submitting sensitive real personal information."
    )

    last_ticket = st.session_state.pop("last_ticket", None)
    if last_ticket:
        st.success(
            f"Report saved! Your Ticket ID is **{format_ticket(last_ticket)}**. "
            "Use it below to check your status anytime."
        )

    with st.form("citizen_report"):
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Your Name", placeholder="e.g. Ravi Kumar")
            mobile = st.text_input(
                "Mobile Number (10 digits)",
                placeholder="e.g. 9876543210",
                max_chars=13,
            )
            area = st.text_input(
                "Village / Area Name",
                placeholder="e.g. Kukatpally",
            )
        with col2:
            issue = st.selectbox("Select Your Problem", ISSUE_OPTIONS)
            urgency = st.selectbox("Urgency Level", URGENCY_OPTIONS, index=0)
            quantity = st.number_input(
                "Required Water (Litres)",
                min_value=0,
                step=100,
                help="Typical household: 100–1,000 L/day. Community tank: 5,000–50,000 L.",
            )

        description = st.text_area(
            "Describe Your Problem",
            placeholder="Briefly mention duration of shortage, households affected, or landmark.",
        )

        confirm_override = st.checkbox(
            "Confirm if submitting a separate report for an area/issue that already has an open complaint "
            "or a very large quantity (> 500,000 L)"
        )

        submitted = st.form_submit_button("Submit Report", type="primary")

        if submitted:
            clean_name = normalize_text(name)
            clean_area = normalize_text(area)
            clean_mobile = mobile.replace(" ", "").replace("-", "").strip()
            clean_desc = description.strip()

            if not clean_name or not clean_area:
                st.error("Please enter your name and village/area.")
            elif not clean_mobile.isdigit() or len(clean_mobile) != 10:
                st.error("Enter a valid 10-digit mobile number.")
            elif quantity <= 0:
                st.error("Required water must be greater than zero.")
            else:
                duplicates = find_duplicate_reports(
                    reports, clean_mobile, clean_area, issue
                )
                very_large = quantity > 500000

                if (duplicates or very_large) and not confirm_override:
                    if duplicates:
                        dup_ids = ", ".join(
                            f"{format_ticket(d['_id'])} ({d.get('Status', 'Pending')})"
                            for d in duplicates[:5]
                        )
                        st.warning(
                            f"Possible duplicate found! Open report(s) already exist for "
                            f"this area/issue: **{dup_ids}**. "
                            "Tick the confirmation checkbox above only if this is a separate request."
                        )
                    if very_large:
                        st.warning(
                            f"{quantity:,.0f} litres is unusually high for a single complaint. "
                            "Please check for extra digits, or tick the confirmation checkbox if intentional."
                        )
                else:
                    new_id = add_record(
                        "reports",
                        {
                            "Name": clean_name,
                            "Mobile": clean_mobile,
                            "Area": clean_area,
                            "Issue": issue,
                            "Urgency": urgency,
                            "Required Litres": int(quantity),
                            "Description": clean_desc,
                            "Status": "Pending",
                            "Time": datetime.now().strftime(TIME_FORMAT),
                            "History": [
                                {
                                    "Status": "Pending",
                                    "Note": "Report submitted via Citizen Portal",
                                    "Time": datetime.now().strftime(TIME_FORMAT),
                                }
                            ],
                        },
                    )
                    st.session_state["last_ticket"] = new_id
                    st.rerun()

    st.markdown("---")
    with st.expander("🔍 Track My Complaint Status"):
        t_col1, t_col2 = st.columns(2)
        with t_col1:
            ticket_input = st.text_input(
                "Ticket ID",
                placeholder="e.g. JN-001 or 1",
                key="track_ticket_id",
            )
        with t_col2:
            last4_input = st.text_input(
                "Last 4 digits of Mobile",
                max_chars=4,
                placeholder="e.g. 3023",
                key="track_last4",
            )

        if st.button("Check Status"):
            raw_id = ticket_input.strip().upper().replace("JN-", "")
            if not raw_id.isdigit():
                st.error("Enter a valid Ticket ID like JN-001 or 1.")
            elif len(last4_input.strip()) != 4 or not last4_input.strip().isdigit():
                st.error("Enter the last 4 digits of the mobile number used.")
            else:
                target_id = int(raw_id)
                match = next(
                    (
                        r
                        for r in reports
                        if r["_id"] == target_id
                        and str(r.get("Mobile", "")).endswith(last4_input.strip())
                    ),
                    None,
                )
                if not match:
                    st.warning("No matching report found. Check your Ticket ID and last 4 digits.")
                else:
                    st.info(
                        f"**{format_ticket(match['_id'])}** — {match.get('Area')} | "
                        f"Issue: {match.get('Issue')} | "
                        f"Status: **{match.get('Status', 'Pending')}**"
                    )
                    if is_delayed(match):
                        st.warning("This open complaint is older than 24 hours (flagged as delayed).")
                    history = match.get("History", [])
                    if history:
                        st.dataframe(
                            pd.DataFrame(history),
                            width="stretch",
                            hide_index=True,
                        )
                    else:
                        st.caption(f"Submitted on {match.get('Time', 'Unknown')} — no further action notes yet.")

# ==============================================================================
# AUTHORITY DASHBOARD
# ==============================================================================
elif page == "Authority Dashboard":
    st.subheader("🏢 Authority Dashboard")
    st.caption(
        "Prototype mode: No secure authority login is implemented yet. "
        "Citizen mobile numbers are masked in the table below."
    )

    if not reports:
        st.info("No citizen reports received yet.")
    else:
        pending_count = sum(r.get("Status", "Pending") == "Pending" for r in reports)
        in_prog_count = sum(r.get("Status", "Pending") == "In Progress" for r in reports)
        resolved_count = sum(r.get("Status", "Pending") == "Resolved" for r in reports)
        delayed_count = sum(is_delayed(r) for r in reports)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Reports", len(reports))
        c2.metric("Pending", pending_count, f"{delayed_count} >24h" if delayed_count else None)
        c3.metric("In Progress", in_prog_count)
        c4.metric("Resolved", resolved_count)

        # Filters & sorting
        f1, f2, f3 = st.columns(3)
        with f1:
            status_filter = st.selectbox(
                "Filter by Status",
                ["All"] + STATUS_OPTIONS,
            )
        with f2:
            area_map = sorted(
                {normalize_text(r.get("Area", "")).title() for r in reports if r.get("Area")}
            )
            area_filter = st.selectbox(
                "Filter by Area",
                ["All"] + area_map,
            )
        with f3:
            sort_mode = st.selectbox(
                "Sort Reports By",
                ["Priority (Urgent & Delayed First)", "Newest First", "Highest Litres First"],
            )

        filtered = []
        for r in reports:
            status = r.get("Status", "Pending")
            norm_area = normalize_text(r.get("Area", "")).title()
            if status_filter != "All" and status != status_filter:
                continue
            if area_filter != "All" and norm_area != area_filter:
                continue
            filtered.append(r)

        if sort_mode == "Priority (Urgent & Delayed First)":
            filtered.sort(
                key=lambda r: (
                    1 if r.get("Status", "Pending") == "Resolved" else 0,
                    0 if is_delayed(r) else 1,
                    urgency_rank(infer_urgency(r)),
                    -safe_int(r.get("Required Litres", 0)),
                )
            )
        elif sort_mode == "Newest First":
            filtered.sort(key=lambda r: r["_id"], reverse=True)
        else:
            filtered.sort(
                key=lambda r: safe_int(r.get("Required Litres", 0)),
                reverse=True,
            )

        st.markdown("### Citizen Reports")
        if filtered:
            rows = []
            for r in filtered:
                delayed_flag = "⚠️ Delayed (>24h)" if is_delayed(r) else "On Time"
                if r.get("Status", "Pending") == "Resolved":
                    delayed_flag = "Closed"
                rows.append(
                    {
                        "Ticket": format_ticket(r["_id"]),
                        "Name": r.get("Name", ""),
                        "Mobile (Masked)": mask_mobile(r.get("Mobile", "")),
                        "Area": normalize_text(r.get("Area", "")).title(),
                        "Issue": r.get("Issue", ""),
                        "Urgency": infer_urgency(r),
                        "Required (L)": safe_int(r.get("Required Litres", 0)),
                        "Status": r.get("Status", "Pending"),
                        "SLA Flag": delayed_flag,
                        "Submitted": r.get("Time", ""),
                        "Last Updated": r.get("Updated At", r.get("Time", "")),
                    }
                )
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        else:
            st.info("No reports match the selected filters.")

        st.markdown("### Update Report Status & Action Log")
        selectable = filtered if filtered else reports
        report_index = st.selectbox(
            "Select Report",
            range(len(selectable)),
            format_func=lambda i: (
                f"{format_ticket(selectable[i]['_id'])} | "
                f"{normalize_text(selectable[i].get('Area', '')).title()} | "
                f"{selectable[i].get('Name', '')} — "
                f"[{selectable[i].get('Status', 'Pending')}]"
            ),
        )
        selected_report = selectable[report_index]
        current_status = selected_report.get("Status", "Pending")
        default_status_idx = (
            STATUS_OPTIONS.index(current_status)
            if current_status in STATUS_OPTIONS
            else 0
        )

        u1, u2 = st.columns(2)
        with u1:
            new_status = st.selectbox(
                "New Status",
                STATUS_OPTIONS,
                index=default_status_idx,
            )
        with u2:
            action_note = st.text_input(
                "Action Note (for tracking)",
                placeholder="e.g. Dispatched tanker review / inspection scheduled",
            )

        if st.button("Update Status", type="primary"):
            if update_report_status(
                selected_report["_id"],
                new_status,
                action_note,
            ):
                set_flash(
                    "success",
                    f"Updated {format_ticket(selected_report['_id'])} to **{new_status}**.",
                )
                st.rerun()
            else:
                st.error("Report not found. Please refresh.")

        with st.expander(f"View Details & History for {format_ticket(selected_report['_id'])}"):
            st.write(f"**Description:** {selected_report.get('Description') or 'No description provided.'}")
            history = selected_report.get("History", [])
            if history:
                st.dataframe(pd.DataFrame(history), width="stretch", hide_index=True)
            else:
                st.caption(
                    f"Created on {selected_report.get('Time', 'Unknown')}. "
                    "Updating status will start recording action history."
                )

        st.markdown("### Area-wise Reports")
        area_counts = (
            pd.Series(
                [normalize_text(r.get("Area", "Unknown")).title() for r in reports]
            )
            .value_counts()
            .sort_index()
        )
        st.bar_chart(area_counts)

# ==============================================================================
# WATER SOURCES
# ==============================================================================
elif page == "Water Sources":
    st.subheader("💧 Water Source Management")
    st.caption(
        "Demo data management: Distance KM is manually entered (not GPS), and "
        "'Water quality verified' is a manual demo flag (not laboratory testing)."
    )

    verified_count = sum(s.get("Quality Verified", False) for s in sources)
    unverified_count = len(sources) - verified_count
    total_usable = sum(
        usable_source_litres(s) for s in sources if s.get("Quality Verified", False)
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Sources", len(sources))
    m2.metric("Verified (Demo Flag)", verified_count)
    m3.metric("Unverified", unverified_count)
    m4.metric("Usable Verified (L)", f"{total_usable:,.0f}")

    with st.expander("➕ Add New Water Source", expanded=not bool(sources)):
        with st.form("source_form"):
            col1, col2 = st.columns(2)
            with col1:
                source_name = st.text_input("Source Name", placeholder="e.g. Demo Tank D")
                location = st.text_input("Source Location", placeholder="e.g. Madhapur")
                distance = st.number_input(
                    "Manual Distance (KM)",
                    min_value=0.0,
                    step=0.5,
                    help="Manually entered approximate distance for demo planning.",
                )
            with col2:
                available = st.number_input(
                    "Available Water (Litres)",
                    min_value=0,
                    step=1000,
                )
                capacity = st.number_input(
                    "Maximum Supply Capacity (Litres)",
                    min_value=0,
                    step=1000,
                )
                verified = st.checkbox("Water quality verified (manual demo flag)")

            confirm_dup_source = st.checkbox(
                "Confirm if adding a source with the same name and location"
            )
            add_source = st.form_submit_button("Add Water Source", type="primary")

            if add_source:
                clean_name = normalize_text(source_name)
                clean_loc = normalize_text(location)
                if not clean_name or not clean_loc:
                    st.error("Enter source name and location.")
                elif available <= 0 or capacity <= 0:
                    st.error("Enter valid water availability and capacity greater than zero.")
                else:
                    exists = any(
                        normalize_text(s.get("Name", "")).lower() == clean_name.lower()
                        and normalize_text(s.get("Location", "")).lower() == clean_loc.lower()
                        for s in sources
                    )
                    if exists and not confirm_dup_source:
                        st.warning(
                            "A source with this name and location already exists. "
                            "Tick the confirmation checkbox if you still want to add it."
                        )
                    else:
                        add_record(
                            "sources",
                            {
                                "Name": clean_name,
                                "Location": clean_loc,
                                "Available Litres": int(available),
                                "Max Supply Litres": int(capacity),
                                "Quality Verified": bool(verified),
                                "Distance KM": float(distance),
                            },
                        )
                        set_flash("success", f"Water source **{clean_name}** added and saved!")
                        st.rerun()

    st.markdown("### Registered Water Sources (Demo Data)")
    if sources:
        source_rows = []
        for s in sources:
            verified_flag = bool(s.get("Quality Verified", False))
            source_rows.append(
                {
                    "ID": s["_id"],
                    "Name": s.get("Name", ""),
                    "Location": s.get("Location", ""),
                    "Available (L)": safe_int(s.get("Available Litres", 0)),
                    "Max Supply (L)": safe_int(s.get("Max Supply Litres", 0)),
                    "Usable Now (L)": int(usable_source_litres(s)),
                    "Manual Distance (KM)": float(s.get("Distance KM", 0)),
                    "Quality Status": (
                        "Verified (Demo Flag)" if verified_flag else "Unverified (Excluded)"
                    ),
                }
            )
        st.dataframe(pd.DataFrame(source_rows), width="stretch", hide_index=True)

        st.markdown("### 🗑️ Delete Water Source")
        source_index = st.selectbox(
            "Select source to delete",
            range(len(sources)),
            format_func=lambda i: (
                f"{sources[i].get('Name', '')} - {sources[i].get('Location', '')} "
                f"(ID: {sources[i]['_id']})"
            ),
            key="delete_source_select",
        )
        confirm_delete = st.checkbox(
            "I confirm I want to permanently delete the selected source."
        )
        if st.button("Delete Selected Source"):
            if not confirm_delete:
                st.warning("Please tick the confirmation checkbox before deleting.")
            else:
                deleted_name = sources[source_index].get("Name", "Source")
                delete_source(sources[source_index]["_id"])
                set_flash("success", f"Water source **{deleted_name}** deleted successfully!")
                st.rerun()
    else:
        st.info("No water sources available.")

# ==============================================================================
# NEARBY SOURCE FINDER
# ==============================================================================
elif page == "Nearby Source Finder":
    st.subheader("🔎 Nearby Water Source Finder")
    st.caption(
        "Decision-support tool only: filters sources marked verified (demo flag), "
        "sorts by manually entered distance (not GPS), and calculates suggested "
        "planning quantities. Not automatic tanker delivery."
    )

    open_areas = sorted(
        {
            normalize_text(r.get("Area", "")).title()
            for r in reports
            if r.get("Status", "Pending") != "Resolved" and r.get("Area")
        }
    )

    col1, col2 = st.columns(2)
    with col1:
        area = st.text_input(
            "Target Area",
            placeholder="e.g. Kukatpally",
            help=(
                "Open report areas: " + ", ".join(open_areas)
                if open_areas
                else "Enter the area needing water support."
            ),
        )
    with col2:
        demand = st.number_input(
            "Required Water (Litres)",
            min_value=0,
            step=1000,
        )

    if st.button("Find Water Sources", type="primary"):
        clean_area = normalize_text(area)
        if not clean_area:
            st.error("Please enter the target area.")
        elif demand <= 0:
            st.error("Enter a water requirement greater than zero.")
        else:
            suitable = []
            excluded = []
            for s in sources:
                usable = usable_source_litres(s)
                if not s.get("Quality Verified", False):
                    excluded.append(
                        {
                            "Source": s.get("Name", ""),
                            "Location": s.get("Location", ""),
                            "Reason Excluded": "Quality not marked verified (safety filter)",
                        }
                    )
                elif usable <= 0:
                    excluded.append(
                        {
                            "Source": s.get("Name", ""),
                            "Location": s.get("Location", ""),
                            "Reason Excluded": "Zero available or supply capacity",
                        }
                    )
                else:
                    suitable.append(s)

            suitable.sort(key=lambda s: float(s.get("Distance KM", 0)))

            remaining = float(demand)
            recommendations = []

            for source in suitable:
                usable = usable_source_litres(source)
                allocated = min(usable, remaining)
                if allocated > 0:
                    recommendations.append(
                        {
                            "Source": source.get("Name", ""),
                            "Location": source.get("Location", ""),
                            "Manual Distance (KM)": float(source.get("Distance KM", 0)),
                            "Available (L)": int(source.get("Available Litres", 0)),
                            "Max Supply (L)": int(source.get("Max Supply Litres", 0)),
                            "Usable (L)": int(usable),
                            "Suggested Litres": int(allocated),
                        }
                    )
                    remaining -= allocated
                if remaining <= 0:
                    break

            total_suggested = int(demand - remaining)
            coverage_pct = min(100.0, (total_suggested / demand) * 100.0) if demand else 0.0

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Demand (L)", f"{demand:,.0f}")
            m2.metric("Suggested Supply (L)", f"{total_suggested:,.0f}")
            m3.metric("Coverage", f"{coverage_pct:.1f}%")
            m4.metric("Shortfall (L)", f"{max(0, int(remaining)):,.0f}")

            if recommendations:
                st.markdown(f"### Planning Suggestions for {clean_area}")
                st.dataframe(
                    pd.DataFrame(recommendations),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.warning("No verified demo water sources are currently available.")

            if remaining > 0:
                st.warning(
                    f"Remaining shortage: **{remaining:,.0f} litres**. "
                    "Suggested next steps: coordinate backup tankers, ration non-essential use, "
                    "or verify additional sources through proper safety testing before adding them."
                )
            else:
                st.success(
                    "The available verified demo sources can cover this planning demand."
                )

            if excluded:
                with st.expander(f"Excluded Sources ({len(excluded)}) — Safety & Capacity Filter"):
                    st.dataframe(
                        pd.DataFrame(excluded),
                        width="stretch",
                        hide_index=True,
                    )

            st.caption(
                "Planning estimate only using demo data and manually entered distances. "
                "Always confirm real-world water quality and stock before dispatch."
            )
