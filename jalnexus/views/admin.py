"""
Higher Authority / Real Administration Dashboard.
Every KPI, complaint, officer metric, water source, verification record, and chart
is queried live from SQLite — zero hardcoded demo numbers.
"""

from datetime import date, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st

from jalnexus.auth import provision_staff_account, require_role, reset_staff_password
from jalnexus.config import PROPOSAL_STATUS_OPTIONS, ROLE_LABELS, STATUS_OPTIONS
from jalnexus.db import (
    assign_complaint_officer,
    get_admin_live_kpis,
    get_complaint_history,
    get_officer_monitoring_stats,
    get_resolution_verifications,
    list_activity_logs,
    list_allocation_proposals,
    list_complaints,
    list_users,
    list_water_sources,
    mask_mobile,
    parse_timestamp,
    review_allocation_proposal,
    set_user_active,
    verify_complaint_resolution,
)
from jalnexus.styles import dashboard_header, empty_state, status_pill
from jalnexus.ui_helpers import (
    render_notifications_panel,
    render_sidebar_shell,
    set_flash,
    show_flash,
)


def _area_summary(complaints: list[dict], sources: list[dict]) -> pd.DataFrame:
    area_map: dict[str, dict] = {}
    for c in complaints:
        area = c["area_norm"]
        b = area_map.setdefault(
            area,
            {
                "Area": area,
                "Total Complaints": 0,
                "Pending": 0,
                "In Progress": 0,
                "Resolved": 0,
                "Verified": 0,
                "Total Demand (L)": 0,
                "Open Demand (L)": 0,
                "Available Supply (L)": 0,
                "Verified Supply (L)": 0,
            },
        )
        b["Total Complaints"] += 1
        b["Total Demand (L)"] += c["required_litres"]
        if c["status"] == "Pending":
            b["Pending"] += 1
            b["Open Demand (L)"] += c["required_litres"]
        elif c["status"] == "In Progress":
            b["In Progress"] += 1
            b["Open Demand (L)"] += c["required_litres"]
        elif c["status"] == "Resolved":
            b["Resolved"] += 1
        elif c["status"] == "Verified":
            b["Verified"] += 1

    # Add water sources by normalized location so supply-only areas are visible too
    for s in sources:
        loc = " ".join(str(s["location"]).strip().split()).title() or "Unknown"
        b = area_map.setdefault(
            loc,
            {
                "Area": loc,
                "Total Complaints": 0,
                "Pending": 0,
                "In Progress": 0,
                "Resolved": 0,
                "Verified": 0,
                "Total Demand (L)": 0,
                "Open Demand (L)": 0,
                "Available Supply (L)": 0,
                "Verified Supply (L)": 0,
            },
        )
        b["Available Supply (L)"] += s["available_litres"]
        if s["quality_verified"]:
            b["Verified Supply (L)"] += s["usable_litres"]

    rows = []
    for b in area_map.values():
        gap = b["Open Demand (L)"] - b["Verified Supply (L)"]
        rows.append(
            {
                **b,
                "Local Supply Gap (L)": max(0, gap),
                "Status": (
                    "Deficit"
                    if gap > 0
                    else ("Monitoring" if (b["Pending"] + b["In Progress"]) > 0 else "Balanced")
                ),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(by=["Total Demand (L)", "Total Complaints"], ascending=False)
    return df


def _complaints_table_df(complaints: list[dict], show_contact_full: bool = False) -> pd.DataFrame:
    rows = []
    for c in complaints:
        contact_email = c.get("citizen_email") or "—"
        contact_mob = c["mobile"] if show_contact_full else mask_mobile(c["mobile"])
        rows.append(
            {
                "Ticket ID": c["ticket_id"],
                "Citizen Name": c["citizen_name"],
                "Email / Mobile": f"{contact_email} | {contact_mob}",
                "Area": c["area_norm"],
                "Category": c["issue"],
                "Required (L)": c["required_litres"],
                "Description": (c["description"] or "—")[:120],
                "Submitted": c["created_at"],
                "Status": c["status"],
                "Assigned Officer": c.get("assigned_officer_name") or "Unassigned",
                "Latest Remark": (c.get("latest_remark") or "—")[:100],
            }
        )
    return pd.DataFrame(rows)


def render_admin_dashboard() -> None:
    user = require_role(("admin",))

    nav_items = [
        ("overview", "🏛️", "Command Overview"),
        ("complaints", "📨", "All Complaints & Verify"),
        ("officers", "👮", "Officer Monitoring"),
        ("resources", "💧", "Water Resources"),
        ("approvals", "✅", "Allocation Approvals"),
        ("analytics", "📊", "Reports & Analytics"),
        ("users", "👥", "Users & Access"),
    ]
    active = render_sidebar_shell(user, nav_items, "overview")
    show_flash()

    kpis = get_admin_live_kpis()
    complaints = list_complaints()
    sources = list_water_sources()
    officers_stats = get_officer_monitoring_stats()
    proposals = list_allocation_proposals()
    area_df = _area_summary(complaints, sources)

    # ------------------------------------------------------------------
    # 1. COMMAND OVERVIEW (10 LIVE DATABASE COUNTS)
    # ------------------------------------------------------------------
    if active == "overview":
        dashboard_header(
            "Higher Authority Command Dashboard",
            f"{user['full_name']} ({user.get('email') or 'No email'}) • Live SQLite Administration",
            "Higher Authority",
        )
        render_notifications_panel(user)

        st.markdown("#### Live Complaint Lifecycle Metrics")
        r1 = st.columns(5)
        r1[0].metric("Total Complaints", kpis["total_complaints"])
        r1[1].metric("Pending", kpis["pending_complaints"])
        r1[2].metric("In Progress", kpis["in_progress_complaints"])
        r1[3].metric("Resolved (Unverified)", kpis["resolved_complaints"])
        r1[4].metric("Verified", kpis["verified_complaints"])

        st.markdown("#### Users & Water Resource Capacity")
        r2 = st.columns(5)
        r2[0].metric("Registered Citizens", kpis["total_citizens"])
        r2[1].metric("Authority Officers", kpis["total_officers"])
        r2[2].metric("Water Sources", kpis["total_sources"], f"{kpis['verified_sources']} flagged verified")
        r2[3].metric("Total Required (L)", f"{kpis['total_required_litres']:,.0f}", f"{kpis['open_required_litres']:,.0f} L open")
        r2[4].metric("Total Available (L)", f"{kpis['total_available_litres']:,.0f}")

        # Action alerts driven strictly by real DB state
        if kpis["resolved_complaints"] > 0:
            st.warning(
                f"**{kpis['resolved_complaints']}** complaint(s) are marked **Resolved** by officers "
                "and awaiting your verification in **All Complaints & Verify**."
            )
        delayed_count = sum(1 for c in complaints if c["is_delayed"])
        if delayed_count > 0:
            st.error(
                f"**{delayed_count}** open complaint(s) have waited more than 24 hours without resolution."
            )
        if kpis["pending_proposals"] > 0:
            st.info(
                f"**{kpis['pending_proposals']}** allocation proposal(s) are awaiting review in **Allocation Approvals**."
            )

        c_left, c_right = st.columns([1.25, 1.0])
        with c_left:
            if not area_df.empty:
                fig_av = px.bar(
                    area_df,
                    x="Area",
                    y=["Total Demand (L)", "Available Supply (L)"],
                    barmode="group",
                    color_discrete_sequence=["#EF4444", "#0284C7"],
                    title="Area-wise Water Demand vs Available Supply (Litres)",
                )
                fig_av.update_layout(height=340, margin=dict(l=20, r=20, t=45, b=20))
                st.plotly_chart(fig_av, width="stretch")
            else:
                empty_state("No area records yet", "Area charts update automatically as records are added.")
        with c_right:
            if complaints:
                sc = pd.Series([c["status"] for c in complaints]).value_counts().reset_index()
                sc.columns = ["Status", "Count"]
                fig_st = px.pie(
                    sc,
                    names="Status",
                    values="Count",
                    hole=0.52,
                    color="Status",
                    color_discrete_map={
                        "Pending": "#F59E0B",
                        "In Progress": "#0284C7",
                        "Resolved": "#10B981",
                        "Verified": "#0D9488",
                    },
                    title="Live Complaint Status Lifecycle",
                )
                fig_st.update_layout(height=340, margin=dict(l=20, r=20, t=45, b=20))
                st.plotly_chart(fig_st, width="stretch")
            else:
                empty_state("No complaints submitted", "Status breakdown appears once citizens submit complaints.")

        st.caption(
            "All counts and charts are queried live from `jalnexus.db`. "
            "Water-source verification flags are manual prototype indicators, not laboratory testing."
        )

    # ------------------------------------------------------------------
    # 2. ALL CITIZEN COMPLAINTS + ASSIGN + VERIFICATION WORKFLOW
    # ------------------------------------------------------------------
    elif active == "complaints":
        dashboard_header(
            "All Citizen Complaints & Resolution Verification",
            "Lifecycle: Pending → In Progress → Resolved → Verified (Higher Authority confirmation required)",
            "Higher Authority",
        )
        if not complaints:
            empty_state("No complaints found", "Submitted citizen complaints will appear here live from SQLite.")
            return

        f1, f2, f3, f4 = st.columns([1.6, 1.1, 1.1, 1.1])
        with f1:
            q = st.text_input("Search Ticket ID or Citizen Name", placeholder="e.g. JN-003 or Sai Teja")
        with f2:
            areas = sorted({c["area_norm"] for c in complaints})
            area_f = st.selectbox("Area", ["All"] + areas)
        with f3:
            status_f = st.selectbox("Status", ["All"] + STATUS_OPTIONS)
        with f4:
            sort_f = st.selectbox("Sort By", ["Latest First", "Priority Score", "Highest Water Demand"])

        d1, d2, d3 = st.columns([1.1, 1.1, 1.5])
        with d1:
            use_date = st.checkbox("Filter by date")
        with d2:
            date_from = st.date_input("Submitted on/after", value=date.today() - timedelta(days=30), disabled=not use_date)
        with d3:
            show_full_contact = st.checkbox("Show unmasked citizen mobile numbers", value=False)

        filtered = []
        for c in complaints:
            if area_f != "All" and c["area_norm"] != area_f:
                continue
            if status_f != "All" and c["status"] != status_f:
                continue
            if q.strip() and q.lower() not in f"{c['ticket_id']} {c['citizen_name']} {c.get('citizen_email') or ''} {c['area_norm']}".lower():
                continue
            if use_date:
                dt = parse_timestamp(c["created_at"])
                if dt and dt.date() < date_from:
                    continue
            filtered.append(c)

        if sort_f == "Latest First":
            filtered.sort(key=lambda x: -x["id"])
        elif sort_f == "Priority Score":
            filtered.sort(key=lambda x: (-x["priority_score"], -x["id"]))
        else:
            filtered.sort(key=lambda x: -x["required_litres"])

        st.markdown(f"**Showing {len(filtered)} of {len(complaints)} real database complaint(s)**")
        if not filtered:
            empty_state("No matching complaints", "Adjust your search or filters.")
            return

        df_table = _complaints_table_df(filtered, show_contact_full=show_full_contact)
        st.dataframe(df_table, width="stretch", hide_index=True)

        st.download_button(
            "⬇️ Export Filtered Complaints (CSV)",
            data=df_table.to_csv(index=False).encode("utf-8"),
            file_name="jalnexus_admin_complaints.csv",
            mime="text/csv",
        )

        st.markdown("---")
        st.markdown("### Complaint Detail, Assignment & Verification")
        sel_ticket = st.selectbox(
            "Open Full Complaint Details",
            [c["ticket_id"] for c in filtered],
            format_func=lambda tid: next(
                f"{c['ticket_id']} | {c['citizen_name']} | {c['area_norm']} [{c['status']}]"
                + (" — Awaiting Verification" if c["status"] == "Resolved" else "")
                for c in filtered if c["ticket_id"] == tid
            ),
        )
        comp = next(c for c in filtered if c["ticket_id"] == sel_ticket)

        stage = {"Pending": 1, "In Progress": 2, "Resolved": 3, "Verified": 4}.get(comp["status"], 1)
        st.progress(stage / 4.0, text=f"Status Lifecycle: Pending → In Progress → Resolved → Verified  |  Current: {comp['status']}")

        det_col, act_col = st.columns([1.25, 1.0], gap="large")
        with det_col:
            contact_disp = (
                f"{comp.get('citizen_email') or 'No email'} | "
                f"{comp['mobile'] if show_full_contact else mask_mobile(comp['mobile'])}"
            )
            st.markdown(
                f"""
                <div class="jn-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                        <h4 style="margin:0;">{comp['ticket_id']} — {comp['area_norm']}</h4>
                        {status_pill(comp['status'])}
                    </div>
                    <p style="margin-top:0.55rem;">
                        <strong>Citizen:</strong> {comp['citizen_name']} ({contact_disp})<br/>
                        <strong>Category:</strong> {comp['issue']} &nbsp;|&nbsp; <strong>Urgency:</strong> {comp['urgency']}<br/>
                        <strong>Required Water:</strong> {comp['required_litres']:,} L &nbsp;|&nbsp; <strong>Priority Score:</strong> {comp['priority_score']}/100<br/>
                        <strong>Submitted:</strong> {comp['created_at']} &nbsp;|&nbsp; <strong>Last Updated:</strong> {comp['updated_at']}<br/>
                        <strong>Assigned Officer:</strong> {comp.get('assigned_officer_name') or 'Unassigned'}<br/>
                        <strong>Latest Remark:</strong> {comp.get('latest_remark') or '—'}
                    </p>
                    <p style="margin-top:0.45rem;"><strong>Description:</strong> {comp['description'] or 'No description provided.'}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with act_col:
            # A. Assign complaint to an active officer
            active_officers = [o for o in officers_stats if o["Status"] == "Active"]
            with st.form(f"admin_assign_{comp['id']}"):
                st.markdown("**Assign to Authority Officer**")
                if not active_officers:
                    st.caption("No active Authority Officers available.")
                    st.form_submit_button("Assign Officer", disabled=True)
                else:
                    officer_ids = [o["id"] for o in active_officers]
                    cur_idx = officer_ids.index(comp["assigned_officer_id"]) if comp.get("assigned_officer_id") in officer_ids else 0
                    chosen_oid = st.selectbox(
                        "Officer",
                        officer_ids,
                        index=cur_idx,
                        format_func=lambda oid: next(f"{o['Officer Name']} ({o['Email']})" for o in active_officers if o["id"] == oid),
                    )
                    assign_note = st.text_input("Assignment Note", placeholder="e.g. Inspect area and update today.")
                    if st.form_submit_button("Assign Officer", width="stretch"):
                        if assign_complaint_officer(comp["id"], chosen_oid, assign_note, user):
                            set_flash("success", f"Assigned **{comp['ticket_id']}** successfully.")
                            st.rerun()

            # B. Resolution Verification Panel (strictly for Resolved -> Verified / Rejected)
            st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
            if comp["status"] == "Resolved":
                with st.form(f"admin_verify_{comp['id']}"):
                    st.markdown("**Verify Officer Resolution**")
                    v_remark = st.text_area(
                        "Verification Remark",
                        placeholder="Confirm water supply restored or explain why further action is needed.",
                    )
                    b1, b2 = st.columns(2)
                    with b1:
                        do_verify = st.form_submit_button("✅ Verify Resolution", type="primary", width="stretch")
                    with b2:
                        do_reject = st.form_submit_button("↩️ Reject & Return", width="stretch")
                    if do_verify:
                        ok, msg = verify_complaint_resolution(comp["id"], "Verified", v_remark, user)
                        if ok:
                            set_flash("success", msg)
                            st.rerun()
                        else:
                            st.error(msg)
                    elif do_reject:
                        ok, msg = verify_complaint_resolution(comp["id"], "Rejected", v_remark, user)
                        if ok:
                            set_flash("warning", msg)
                            st.rerun()
                        else:
                            st.error(msg)
            elif comp["status"] == "Verified":
                st.success(
                    f"Verified by **{comp.get('verified_by_name') or 'Higher Authority'}** on "
                    f"**{comp.get('verified_at') or ''}**\n\nRemark: {comp.get('verification_remark') or '—'}"
                )
            else:
                st.info(
                    "Verification is enabled once an Authority Officer marks this complaint as **Resolved**. "
                    "Complaints never become Verified automatically."
                )

        # Full audit history & verification records
        h_tab, v_tab = st.tabs(["Complete Status History", "Verification Decisions"])
        with h_tab:
            history = get_complaint_history(comp["id"])
            if history:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Time": h["created_at"],
                                "Status": h["status"],
                                "Actor": f"{h['updated_by_name']} ({h['updated_by_role']})",
                                "Remark": h["remark"],
                            }
                            for h in history
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.caption("No history recorded yet.")
        with v_tab:
            verifs = get_resolution_verifications(comp["id"])
            if verifs:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Reviewed At": v["reviewed_at"],
                                "Decision": v["decision"],
                                "Reviewed By": v["reviewed_by_name"],
                                "Remark": v["remark"],
                            }
                            for v in verifs
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.caption("No verification decisions recorded for this complaint yet.")

    # ------------------------------------------------------------------
    # 3. AUTHORITY OFFICER MONITORING
    # ------------------------------------------------------------------
    elif active == "officers":
        dashboard_header(
            "Authority Officer Monitoring",
            "Live workloads, assignment counts, and last recorded activity from SQLite.",
            "Higher Authority",
        )
        if not officers_stats:
            empty_state(
                "No Authority Officers registered",
                "Provision an authorized officer account under 'Users & Access'.",
            )
            return

        off_df = pd.DataFrame(officers_stats).drop(columns=["id"], errors="ignore")
        st.dataframe(off_df, width="stretch", hide_index=True)

        st.download_button(
            "⬇️ Export Officer Monitoring (CSV)",
            data=off_df.to_csv(index=False).encode("utf-8"),
            file_name="jalnexus_officer_monitoring.csv",
            mime="text/csv",
        )

        # Officer workload chart
        fig_off = px.bar(
            off_df,
            x="Officer Name",
            y=["Pending", "In Progress", "Resolved", "Verified"],
            barmode="stack",
            color_discrete_sequence=["#F59E0B", "#0284C7", "#10B981", "#0D9488"],
            title="Assigned Complaints by Officer & Status (Real DB Counts)",
        )
        fig_off.update_layout(height=320, margin=dict(l=20, r=20, t=45, b=20))
        st.plotly_chart(fig_off, width="stretch")

        # Quick assignment tool for unassigned/pending complaints
        unassigned = [c for c in complaints if not c.get("assigned_officer_id") and c["status"] != "Verified"]
        active_officers = [o for o in officers_stats if o["Status"] == "Active"]
        if unassigned and active_officers:
            st.markdown("### Assign Unassigned Complaints")
            with st.form("quick_assign_form"):
                c1, c2 = st.columns(2)
                with c1:
                    comp_id = st.selectbox(
                        "Complaint",
                        [c["id"] for c in unassigned],
                        format_func=lambda cid: next(
                            f"{c['ticket_id']} | {c['area_norm']} | {c['issue']} ({c['required_litres']:,} L)"
                            for c in unassigned if c["id"] == cid
                        ),
                    )
                with c2:
                    officer_id = st.selectbox(
                        "Assign To",
                        [o["id"] for o in active_officers],
                        format_func=lambda oid: next(
                            f"{o['Officer Name']} ({o['Email']})" for o in active_officers if o["id"] == oid
                        ),
                    )
                note = st.text_input("Assignment Note", placeholder="Please follow up and update status.")
                if st.form_submit_button("Assign Complaint", type="primary"):
                    if assign_complaint_officer(comp_id, officer_id, note, user):
                        set_flash("success", "Complaint assigned to officer.")
                        st.rerun()

        with st.expander("Recent System Activity Logs"):
            logs = list_activity_logs(limit=40)
            if logs:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Time": l["created_at"],
                                "Actor": l["actor_name"],
                                "Role": ROLE_LABELS.get(l["actor_role"], l["actor_role"]),
                                "Action": l["action"],
                                "Entity": l["entity_id"],
                                "Details": l["details"],
                            }
                            for l in logs
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )

    # ------------------------------------------------------------------
    # 4. WATER RESOURCE MONITORING
    # ------------------------------------------------------------------
    elif active == "resources":
        dashboard_header(
            "Water Resource Monitoring",
            "Review all stored water-source records and compare area-wise demand vs available supply.",
            "Higher Authority",
        )
        st.caption(
            "Honesty note: 'Verification Status' is a manual prototype checkbox flag, "
            "**not** laboratory-certified drinking-water testing. Distances are manually entered values."
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Registered Sources", len(sources))
        m2.metric("Flagged Verified", sum(s["quality_verified"] for s in sources))
        m3.metric("Total Available (L)", f"{sum(s['available_litres'] for s in sources):,.0f}")
        m4.metric("Usable Verified (L)", f"{sum(s['usable_litres'] for s in sources if s['quality_verified']):,.0f}")

        if sources:
            s_df = pd.DataFrame(
                [
                    {
                        "ID": f"WS-{s['id']:03d}",
                        "Source Name": s["name"],
                        "Location": s["location"],
                        "Available Water (L)": s["available_litres"],
                        "Max Supply Capacity (L)": s["max_supply_litres"],
                        "Usable Now (L)": s["usable_litres"],
                        "Entered Distance (KM)": s["distance_km"],
                        "Verification Status": (
                            "Flagged Verified (Manual)" if s["quality_verified"] else "Unverified Flag"
                        ),
                    }
                    for s in sources
                ]
            )
            st.dataframe(s_df, width="stretch", hide_index=True)
        else:
            empty_state("No water sources found", "Authority Officers can add sources from their dashboard.")

        st.markdown("### Area-wise Demand vs Available Water")
        if not area_df.empty:
            st.dataframe(area_df, width="stretch", hide_index=True)
            fig_r = px.bar(
                area_df,
                x="Area",
                y=["Open Demand (L)", "Available Supply (L)", "Verified Supply (L)"],
                barmode="group",
                color_discrete_sequence=["#EF4444", "#0284C7", "#0D9488"],
                title="Area-wise Open Demand vs Available & Verified Supply (L)",
            )
            fig_r.update_layout(height=360, margin=dict(l=20, r=20, t=45, b=20))
            st.plotly_chart(fig_r, width="stretch")

    # ------------------------------------------------------------------
    # 5. ALLOCATION PROPOSALS APPROVAL
    # ------------------------------------------------------------------
    elif active == "approvals":
        dashboard_header(
            "Allocation Proposal Approvals",
            "Approve or reject source-allocation planning proposals submitted by Authority Officers.",
            "Higher Authority",
        )
        filter_status = st.selectbox("Filter Proposals", ["All"] + PROPOSAL_STATUS_OPTIONS)
        shown = [p for p in proposals if filter_status == "All" or p["status"] == filter_status]
        if not shown:
            empty_state(
                "No allocation proposals submitted yet",
                "Officers can submit proposals from their 'Source Matching & Proposals' page.",
            )
            return

        for p in shown:
            with st.expander(
                f"{p['proposal_code']} — {p['area_norm']} | Suggested {p['suggested_litres']:,} L / "
                f"Req {p['requested_litres']:,} L [{p['status']}]",
                expanded=(p["status"] == "Pending Approval"),
            ):
                st.markdown(
                    f"**Status:** {status_pill(p['status'])} &nbsp;|&nbsp; "
                    f"**Officer:** {p['created_by_name'] or 'Officer'} ({p['created_at']})",
                    unsafe_allow_html=True,
                )
                st.write(f"**Officer Note:** {p['officer_note'] or '—'}")
                if p["plan"]:
                    st.dataframe(
                        pd.DataFrame(p["plan"]).drop(columns=["source_id"], errors="ignore"),
                        width="stretch",
                        hide_index=True,
                    )
                if p["status"] == "Pending Approval":
                    with st.form(f"admin_prop_{p['id']}"):
                        admin_remark = st.text_input("Admin Remark")
                        c1, c2 = st.columns(2)
                        with c1:
                            ok_btn = st.form_submit_button("✅ Approve Plan", type="primary", width="stretch")
                        with c2:
                            no_btn = st.form_submit_button("❌ Reject Plan", width="stretch")
                        if ok_btn:
                            review_allocation_proposal(p["id"], "Approved", admin_remark, user)
                            set_flash("success", f"Approved **{p['proposal_code']}**.")
                            st.rerun()
                        elif no_btn:
                            review_allocation_proposal(p["id"], "Rejected", admin_remark, user)
                            set_flash("warning", f"Rejected **{p['proposal_code']}**.")
                            st.rerun()
                else:
                    st.info(f"Reviewed by **{p['reviewed_by_name']}** ({p['reviewed_at']}): {p['admin_remark']}")

    # ------------------------------------------------------------------
    # 6. REPORTS & ANALYTICS (6 REAL DB CHARTS + CSV EXPORTS)
    # ------------------------------------------------------------------
    elif active == "analytics":
        dashboard_header(
            "Reports & Analytics",
            "All charts and downloadable CSV reports use live records from SQLite.",
            "Higher Authority",
        )
        if not complaints and not sources:
            empty_state("No data yet", "Charts will populate once complaints or sources exist.")
            return

        r1c1, r1c2 = st.columns(2)
        with r1c1:
            if complaints:
                ac = pd.Series([c["area_norm"] for c in complaints]).value_counts().reset_index()
                ac.columns = ["Area", "Complaints"]
                fig1 = px.bar(ac, x="Area", y="Complaints", color="Complaints", color_continuous_scale="Blues",
                              title="1. Area-wise Complaint Distribution")
                fig1.update_layout(height=320, margin=dict(l=20, r=20, t=42, b=20))
                st.plotly_chart(fig1, width="stretch")
        with r1c2:
            if complaints:
                sc = pd.Series([c["status"] for c in complaints]).value_counts().reset_index()
                sc.columns = ["Status", "Count"]
                fig2 = px.pie(
                    sc, names="Status", values="Count", hole=0.5, color="Status",
                    color_discrete_map={"Pending": "#F59E0B", "In Progress": "#0284C7", "Resolved": "#10B981", "Verified": "#0D9488"},
                    title="2. Complaint Status Distribution",
                )
                fig2.update_layout(height=320, margin=dict(l=20, r=20, t=42, b=20))
                st.plotly_chart(fig2, width="stretch")

        r2c1, r2c2 = st.columns(2)
        with r2c1:
            if not area_df.empty:
                fig3 = px.bar(area_df, x="Area", y="Total Demand (L)", color="Total Demand (L)",
                              color_continuous_scale="Reds", title="3. Total Water Demand by Area (L)")
                fig3.update_layout(height=320, margin=dict(l=20, r=20, t=42, b=20))
                st.plotly_chart(fig3, width="stretch")
        with r2c2:
            if not area_df.empty:
                fig4 = px.bar(area_df, x="Area", y="Available Supply (L)", color="Available Supply (L)",
                              color_continuous_scale="Teal", title="4. Available Water Supply by Area (L)")
                fig4.update_layout(height=320, margin=dict(l=20, r=20, t=42, b=20))
                st.plotly_chart(fig4, width="stretch")

        r3c1, r3c2 = st.columns(2)
        with r3c1:
            p_dates = [
                parse_timestamp(c["created_at"]).date().isoformat()
                for c in complaints
                if c["status"] == "Pending" and parse_timestamp(c["created_at"])
            ]
            if p_dates:
                pd_df = pd.Series(p_dates).value_counts().sort_index().reset_index()
                pd_df.columns = ["Date", "Pending Complaints"]
                fig5 = px.line(pd_df, x="Date", y="Pending Complaints", markers=True, title="5. Pending Complaints Over Time")
                fig5.update_traces(line_color="#F59E0B", marker_size=8)
                fig5.update_layout(height=300, margin=dict(l=20, r=20, t=42, b=20))
                st.plotly_chart(fig5, width="stretch")
            else:
                st.info("No pending complaints with timestamps to plot.")
        with r3c2:
            rv_rows = []
            for c in complaints:
                if c["status"] in ("Resolved", "Verified"):
                    dt = parse_timestamp(c["verified_at"] if c["status"] == "Verified" and c.get("verified_at") else c["updated_at"])
                    if dt:
                        rv_rows.append({"Date": dt.date().isoformat(), "Status": c["status"]})
            if rv_rows:
                rv_df = pd.DataFrame(rv_rows).value_counts().reset_index(name="Count").sort_values("Date")
                fig6 = px.bar(
                    rv_df, x="Date", y="Count", color="Status", barmode="group",
                    color_discrete_map={"Resolved": "#10B981", "Verified": "#0D9488"},
                    title="6. Resolved & Verified Complaint Trends",
                )
                fig6.update_layout(height=300, margin=dict(l=20, r=20, t=42, b=20))
                st.plotly_chart(fig6, width="stretch")
            else:
                st.info("No Resolved or Verified complaints yet to plot trends.")

        st.markdown("### Export CSV Reports")
        ex1, ex2, ex3, ex4 = st.columns(4)
        with ex1:
            if complaints:
                st.download_button(
                    "⬇️ Complaints CSV",
                    data=_complaints_table_df(complaints).to_csv(index=False).encode("utf-8"),
                    file_name="jalnexus_complaints_report.csv",
                    mime="text/csv",
                    width="stretch",
                )
        with ex2:
            if not area_df.empty:
                st.download_button(
                    "⬇️ Area Summary CSV",
                    data=area_df.to_csv(index=False).encode("utf-8"),
                    file_name="jalnexus_area_report.csv",
                    mime="text/csv",
                    width="stretch",
                )
        with ex3:
            if officers_stats:
                st.download_button(
                    "⬇️ Officers CSV",
                    data=pd.DataFrame(officers_stats).drop(columns=["id"], errors="ignore").to_csv(index=False).encode("utf-8"),
                    file_name="jalnexus_officers_report.csv",
                    mime="text/csv",
                    width="stretch",
                )
        with ex4:
            verifs = get_resolution_verifications()
            if verifs:
                st.download_button(
                    "⬇️ Verifications CSV",
                    data=pd.DataFrame(verifs).to_csv(index=False).encode("utf-8"),
                    file_name="jalnexus_verifications_report.csv",
                    mime="text/csv",
                    width="stretch",
                )

    # ------------------------------------------------------------------
    # 7. USERS, ROLES & SECURE STAFF PROVISIONING
    # ------------------------------------------------------------------
    elif active == "users":
        dashboard_header(
            "User & Role Management",
            "Inspect registered accounts and provision authorised Officer or Higher Authority accounts (Gmail + bcrypt).",
            "Higher Authority",
        )
        users = list_users()
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "ID": f"U-{u['id']}",
                        "Full Name": u["full_name"],
                        "Role": ROLE_LABELS.get(u["role"], u["role"]),
                        "Email": u["email"] or "—",
                        "Mobile (Masked)": mask_mobile(u["mobile"]),
                        "Area": u["area"] or "—",
                        "Active": "Yes" if u["is_active"] else "Disabled",
                        "Temp PW Pending": "Yes" if u.get("must_change_password") else "No",
                        "Demo": "Yes" if u["is_demo"] else "No",
                        "Created": u["created_at"],
                    }
                    for u in users
                ]
            ),
            width="stretch",
            hide_index=True,
        )

        st.markdown("### Provision Authorised Staff Account")
        st.caption(
            "Creates a real database account hashed with bcrypt so authorised officers or directors "
            "can log in using their registered Gmail address and password. "
            "They will be forced to replace the temporary password on their first login."
        )
        with st.form("admin_provision_staff", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                st_name = st.text_input("Full Name *")
                st_email = st.text_input("Registered Gmail / Email *", placeholder="e.g. director@gmail.com")
                st_mobile = st.text_input("10-digit Mobile *", max_chars=13)
            with c2:
                st_role = st.selectbox("Role *", ["authority", "admin"], format_func=lambda r: ROLE_LABELS[r])
                st_area = st.text_input("Zone / Area", value="District HQ")
                st_desig = st.text_input("Designation", placeholder="e.g. Assistant Engineer")
            p1, p2 = st.columns(2)
            with p1:
                st_pw = st.text_input("Temporary Password *", type="password")
            with p2:
                st_pw2 = st.text_input("Confirm Password *", type="password")
            if st.form_submit_button("Create Authorised Account", type="primary"):
                ok, msg, _ = provision_staff_account(
                    full_name=st_name,
                    email=st_email,
                    mobile=st_mobile,
                    password=st_pw,
                    confirm_password=st_pw2,
                    role=st_role,
                    area=st_area,
                    designation=st_desig,
                    actor=user,
                )
                if ok:
                    set_flash("success", msg)
                    st.rerun()
                else:
                    st.error(msg)

        other_users = [u for u in users if u["id"] != user["id"]]
        staff_accounts = [u for u in users if u["role"] in ("authority", "admin")]
        if staff_accounts:
            st.markdown("### Reset Staff Password (Admin Only)")
            with st.form("admin_reset_staff_pw", clear_on_submit=True):
                reset_email = st.selectbox(
                    "Select Authorised Account",
                    [u["email"] or u["mobile"] for u in staff_accounts],
                    format_func=lambda ident: next(
                        f"U-{u['id']} — {u['full_name']} ({ROLE_LABELS.get(u['role'], u['role'])}) [{ident}]"
                        for u in staff_accounts if (u["email"] or u["mobile"]) == ident
                    ),
                )
                r1, r2 = st.columns(2)
                with r1:
                    rp1 = st.text_input("New Password *", type="password")
                with r2:
                    rp2 = st.text_input("Confirm New Password *", type="password")
                if st.form_submit_button("Reset Password Securely"):
                    ok, msg = reset_staff_password(reset_email, rp1, rp2, actor=user)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

        if other_users:
            st.markdown("### Enable / Disable Account")
            target_id = st.selectbox(
                "Select Account",
                [u["id"] for u in other_users],
                format_func=lambda uid: next(
                    f"U-{u['id']} — {u['full_name']} ({ROLE_LABELS.get(u['role'], u['role'])}) "
                    f"[{'Active' if u['is_active'] else 'Disabled'}]"
                    for u in other_users if u["id"] == uid
                ),
            )
            target = next(u for u in other_users if u["id"] == target_id)
            new_state = not bool(target["is_active"])
            if st.button("Disable Account" if target["is_active"] else "Re-enable Account"):
                set_user_active(target_id, new_state)
                set_flash("success", f"Account **U-{target_id}** updated to {'Active' if new_state else 'Disabled'}.")
                st.rerun()
