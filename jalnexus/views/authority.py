"""Dedicated Authority Officer Dashboard (complaints, water sources, matching proposals, analytics)."""

from datetime import date, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from jalnexus.auth import require_role
from jalnexus.config import OFFICER_STATUS_OPTIONS, STATUS_OPTIONS
from jalnexus.db import (
    create_allocation_proposal,
    create_water_source,
    delete_water_source,
    get_complaint_history,
    list_activity_logs,
    list_allocation_proposals,
    list_complaints,
    list_water_sources,
    mask_mobile,
    normalize_text,
    parse_timestamp,
    update_complaint_status,
    update_water_source,
)
from jalnexus.i18n import t
from jalnexus.matching import match_water_sources
from jalnexus.styles import dashboard_header, empty_state, status_pill
from jalnexus.ui_helpers import (
    render_notifications_panel,
    render_sidebar_shell,
    set_flash,
    show_flash,
)


def _complaints_to_df(complaints: list[dict], mask_phones: bool = True) -> pd.DataFrame:
    rows = []
    for c in complaints:
        rows.append(
            {
                "Ticket": c["ticket_id"],
                "Citizen": c["citizen_name"],
                "Mobile": mask_mobile(c["mobile"]) if mask_phones else c["mobile"],
                "Area": c["area_norm"],
                "Category": c["issue"],
                "Urgency": c["urgency"],
                "Demand (L)": c["required_litres"],
                "Priority": c["priority_score"],
                "Status": c["status"],
                "Assigned Officer": c.get("assigned_officer_name") or "Unassigned",
                "SLA": (
                    "Delayed (>24h)"
                    if c["is_delayed"]
                    else ("Closed" if c["status"] in ("Resolved", "Verified") else "Active")
                ),
                "Submitted": c["created_at"],
                "Updated": c["updated_at"],
            }
        )
    return pd.DataFrame(rows)


def render_authority_dashboard() -> None:
    user = require_role(("authority",))
    lang = st.session_state.get("lang", "en")

    nav_items = [
        ("overview", "🏠", t("overview", lang)),
        ("complaints", "📨", t("complaints_mgmt", lang)),
        ("sources", "💧", t("water_sources", lang)),
        ("matching", "🔎", t("source_matching", lang)),
        ("analytics", "📊", t("analytics", lang)),
    ]
    active = render_sidebar_shell(user, nav_items, "overview")
    show_flash()

    complaints = list_complaints()
    sources = list_water_sources()
    proposals = list_allocation_proposals()

    # ------------------------------------------------------------------
    # OVERVIEW
    # ------------------------------------------------------------------
    if active == "overview":
        dashboard_header(
            "Authority Operations Overview",
            f"Signed in as {user['full_name']} • {user.get('designation') or 'Officer'}",
            "Authority Officer",
        )
        render_notifications_panel(user)

        total_c = len(complaints)
        pending_c = sum(1 for c in complaints if c["status"] == "Pending")
        inprog_c = sum(1 for c in complaints if c["status"] == "In Progress")
        resolved_c = sum(1 for c in complaints if c["status"] == "Resolved")
        verified_c = sum(1 for c in complaints if c["status"] == "Verified")
        delayed_c = sum(1 for c in complaints if c["is_delayed"])
        avail_total = sum(s["available_litres"] for s in sources)
        usable_verified = sum(s["usable_litres"] for s in sources if s["quality_verified"])

        k1, k2, k3 = st.columns(3)
        k1.metric("Total Complaints", total_c, f"{delayed_c} >24h" if delayed_c else "No delayed")
        k2.metric("Pending", pending_c)
        k3.metric("In Progress", inprog_c)

        k4, k5, k6 = st.columns(3)
        k4.metric("Resolved (Awaiting Verify)", resolved_c)
        k5.metric("Verified by Higher Authority", verified_c)
        k6.metric("Available Water Qty", f"{avail_total:,.0f} L", f"{usable_verified:,.0f} L usable verified")

        if delayed_c > 0:
            st.warning(
                f"**{delayed_c}** open complaint(s) have been waiting for more than 24 hours. "
                "Review them in **Complaint Management**."
            )

        st.markdown("### Highest-Priority Open Complaints")
        open_sorted = sorted(
            [c for c in complaints if c["status"] not in ("Resolved", "Verified")],
            key=lambda x: (-x["priority_score"], x["id"]),
        )[:5]
        if not open_sorted:
            empty_state("All clear!", "No open complaints require immediate attention.")
        else:
            st.dataframe(_complaints_to_df(open_sorted, mask_phones=True), width="stretch", hide_index=True)

        st.markdown("### Recent My Proposals")
        if proposals:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Code": p["proposal_code"],
                            "Area": p["area_norm"],
                            "Requested (L)": p["requested_litres"],
                            "Suggested (L)": p["suggested_litres"],
                            "Shortfall (L)": p["shortfall_litres"],
                            "Status": p["status"],
                            "Admin Remark": p["admin_remark"] or "—",
                        }
                        for p in proposals[:5]
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        else:
            st.caption("No allocation proposals submitted yet. Use 'Source Matching & Proposals' to create one.")

        with st.expander("Recent Activity Log"):
            logs = list_activity_logs(limit=12)
            if logs:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Time": l["created_at"],
                                "Actor": l["actor_name"],
                                "Action": l["action"],
                                "Target": l["entity_id"],
                                "Details": l["details"],
                            }
                            for l in logs
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )

    # ------------------------------------------------------------------
    # COMPLAINT MANAGEMENT
    # ------------------------------------------------------------------
    elif active == "complaints":
        dashboard_header(
            t("complaints_mgmt", lang),
            "Search, filter, prioritize, update status, record remarks, and export reports.",
            "Authority Officer",
        )
        if not complaints:
            empty_state("No citizen complaints", "Complaints submitted by citizens will appear here.")
            return

        # Filters
        f1, f2, f3, f4 = st.columns([1.6, 1.1, 1.1, 1.2])
        with f1:
            q = st.text_input("Search (ticket / name / area / issue)", placeholder="e.g. JN-001 or Kukatpally")
        with f2:
            areas = sorted({c["area_norm"] for c in complaints})
            area_filter = st.selectbox("Area", ["All"] + areas)
        with f3:
            status_filter = st.selectbox("Status", ["All"] + STATUS_OPTIONS)
        with f4:
            sort_opt = st.selectbox(
                "Sort By",
                ["Priority Score", "Newest First", "Oldest First", "Highest Demand"],
            )

        d1, d2, d3 = st.columns([1.1, 1.1, 1.2])
        with d1:
            use_date_filter = st.checkbox("Filter by submission date")
        with d2:
            date_from = st.date_input("From", value=date.today() - timedelta(days=30), disabled=not use_date_filter)
        with d3:
            only_mine = st.checkbox("Assigned to me only", value=False)
            mask_phones = st.checkbox("Mask citizen mobile numbers", value=True)

        filtered = []
        for c in complaints:
            if area_filter != "All" and c["area_norm"] != area_filter:
                continue
            if status_filter != "All" and c["status"] != status_filter:
                continue
            if only_mine and c.get("assigned_officer_id") != user["id"]:
                continue
            if q.strip() and q.lower() not in f"{c['ticket_id']} {c['citizen_name']} {c['area_norm']} {c['issue']} {c['description']}".lower():
                continue
            if use_date_filter:
                dt = parse_timestamp(c["created_at"])
                if dt and dt.date() < date_from:
                    continue
            filtered.append(c)

        if sort_opt == "Priority Score":
            filtered.sort(key=lambda x: (-x["priority_score"], x["id"]))
        elif sort_opt == "Newest First":
            filtered.sort(key=lambda x: -x["id"])
        elif sort_opt == "Oldest First":
            filtered.sort(key=lambda x: x["id"])
        else:
            filtered.sort(key=lambda x: -x["required_litres"])

        st.markdown(f"**Showing {len(filtered)} of {len(complaints)} complaint(s)**")
        if not filtered:
            empty_state("No matching complaints", "Adjust your search or filter selections.")
            return

        df_view = _complaints_to_df(filtered, mask_phones=mask_phones)
        st.dataframe(df_view, width="stretch", hide_index=True)

        csv_bytes = df_view.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Export Filtered Complaints (CSV)",
            data=csv_bytes,
            file_name="jalnexus_complaints_export.csv",
            mime="text/csv",
        )

        st.markdown("---")
        st.markdown("### Update Complaint Status & Remarks")
        sel_ticket = st.selectbox(
            "Select Complaint",
            [c["ticket_id"] for c in filtered],
            format_func=lambda tid: next(
                (f"{c['ticket_id']} | {c['area_norm']} | {c['citizen_name']} [{c['status']}]"
                 + (" ⚠️ >24h" if c["is_delayed"] else "")
                 for c in filtered if c["ticket_id"] == tid),
                tid,
            ),
        )
        comp = next(c for c in filtered if c["ticket_id"] == sel_ticket)

        detail_col, act_col = st.columns([1.2, 1.0], gap="large")
        with detail_col:
            st.markdown(
                f"""
                <div class="jn-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                        <h4 style="margin:0;">{comp['ticket_id']} — {comp['area_norm']}</h4>
                        {status_pill(comp['status'])}
                    </div>
                    <p style="margin-top:0.45rem;">
                        <strong>Citizen:</strong> {comp['citizen_name']} ({mask_mobile(comp['mobile']) if mask_phones else comp['mobile']})<br/>
                        <strong>Category:</strong> {comp['issue']} &nbsp;|&nbsp; <strong>Urgency:</strong> {comp['urgency']}<br/>
                        <strong>Demand:</strong> {comp['required_litres']:,} L &nbsp;|&nbsp; <strong>Priority:</strong> {comp['priority_score']}/100<br/>
                        <strong>Submitted:</strong> {comp['created_at']}
                    </p>
                    <p style="margin-top:0.4rem;"><strong>Description:</strong> {comp['description'] or 'No description provided.'}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.caption("Priority rule breakdown: " + " · ".join(comp["priority_reasons"]))

        with act_col:
            if comp["status"] == "Verified":
                st.success(
                    f"This complaint has been **Verified** by Higher Authority "
                    f"({comp.get('verified_by_name') or 'Director'} on {comp.get('verified_at') or ''})."
                )
            else:
                with st.form("officer_update_status_form"):
                    curr_idx = (
                        OFFICER_STATUS_OPTIONS.index(comp["status"])
                        if comp["status"] in OFFICER_STATUS_OPTIONS
                        else 0
                    )
                    new_status = st.selectbox("New Status", OFFICER_STATUS_OPTIONS, index=curr_idx)
                    remark = st.text_area(
                        "Authority Remark / Action Note",
                        placeholder="e.g. Site inspection completed / water supply restored.",
                    )
                    st.caption(
                        "Note: Marking a complaint **Resolved** sends it to Higher Authority "
                        "for verification. Officers cannot mark complaints as Verified."
                    )
                    save_btn = st.form_submit_button("Update Status & Notify", type="primary", width="stretch")
                    if save_btn:
                        if update_complaint_status(comp["id"], new_status, remark, user):
                            extra = " (sent to Higher Authority for verification)" if new_status == "Resolved" else ""
                            set_flash("success", f"Updated **{comp['ticket_id']}** to **{new_status}**{extra}.")
                            st.rerun()
                        else:
                            st.error("Failed to update complaint.")

        with st.expander(f"Status History for {comp['ticket_id']}"):
            history = get_complaint_history(comp["id"])
            if history:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Time": h["created_at"],
                                "Status": h["status"],
                                "Updated By": f"{h['updated_by_name']} ({h['updated_by_role']})",
                                "Remark": h["remark"],
                            }
                            for h in history
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )

    # ------------------------------------------------------------------
    # WATER SOURCE MANAGEMENT (ADD / EDIT / VERIFY / DELETE)
    # ------------------------------------------------------------------
    elif active == "sources":
        dashboard_header(
            t("water_sources", lang),
            "Add, edit, verify, and manage demo water sources, stock, and supply capacity.",
            "Authority Officer",
        )
        st.caption(
            "Honesty note: Distances are manually entered planning values (not GPS), and "
            "'Quality Verified' is a manual verification flag (not laboratory sensor integration)."
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Sources", len(sources))
        m2.metric("Verified", sum(s["quality_verified"] for s in sources))
        m3.metric("Total Available (L)", f"{sum(s['available_litres'] for s in sources):,.0f}")
        m4.metric(
            "Usable Verified (L)",
            f"{sum(s['usable_litres'] for s in sources if s['quality_verified']):,.0f}",
        )

        if sources:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "ID": f"WS-{s['id']:03d}",
                            "Name": s["name"],
                            "Location": s["location"],
                            "Available (L)": s["available_litres"],
                            "Max Supply (L)": s["max_supply_litres"],
                            "Usable Now (L)": s["usable_litres"],
                            "Distance (KM)": s["distance_km"],
                            "Verified": "Yes (Flag)" if s["quality_verified"] else "No (Excluded)",
                            "Updated": s["updated_at"],
                        }
                        for s in sources
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        else:
            empty_state("No water sources registered", "Add your first water source below.")

        tab_add, tab_edit, tab_del = st.tabs(["➕ Add New Source", "✏️ Edit Existing Source", "🗑️ Delete Source"])

        with tab_add:
            with st.form("officer_add_source"):
                c1, c2 = st.columns(2)
                with c1:
                    s_name = st.text_input("Source Name *", placeholder="e.g. Demo Reservoir D")
                    s_loc = st.text_input("Location *", placeholder="e.g. Madhapur")
                    s_dist = st.number_input("Manual Distance (KM)", min_value=0.0, step=0.5, value=4.0)
                with c2:
                    s_avail = st.number_input("Available Quantity (Litres) *", min_value=0, step=1000, value=25000)
                    s_cap = st.number_input("Max Supply Capacity (Litres) *", min_value=0, step=1000, value=20000)
                    s_ver = st.checkbox("Quality verified (manual flag)")
                s_notes = st.text_input("Notes (optional)", placeholder="Inspection date / tank note")
                s_demo = st.checkbox("Mark as demo data", value=True)
                add_btn = st.form_submit_button("Add Water Source", type="primary")
                if add_btn:
                    if not normalize_text(s_name) or not normalize_text(s_loc):
                        st.error("Enter source name and location.")
                    elif s_avail <= 0 or s_cap <= 0:
                        st.error("Available quantity and supply capacity must be greater than zero.")
                    else:
                        new_id = create_water_source(
                            s_name, s_loc, int(s_avail), int(s_cap),
                            float(s_dist), bool(s_ver), s_notes, user, is_demo=s_demo,
                        )
                        set_flash("success", f"Added source **WS-{new_id:03d} ({normalize_text(s_name)})**.")
                        st.rerun()

        with tab_edit:
            if not sources:
                st.info("No sources available to edit.")
            else:
                edit_id = st.selectbox(
                    "Choose source to edit",
                    [s["id"] for s in sources],
                    format_func=lambda sid: next(
                        f"WS-{s['id']:03d} — {s['name']} ({s['location']})"
                        for s in sources if s["id"] == sid
                    ),
                    key="edit_source_picker",
                )
                src = next(s for s in sources if s["id"] == edit_id)
                with st.form(f"officer_edit_source_{edit_id}"):
                    c1, c2 = st.columns(2)
                    with c1:
                        e_name = st.text_input("Source Name", value=src["name"])
                        e_loc = st.text_input("Location", value=src["location"])
                        e_dist = st.number_input("Manual Distance (KM)", min_value=0.0, step=0.5, value=float(src["distance_km"]))
                    with c2:
                        e_avail = st.number_input("Available Quantity (Litres)", min_value=0, step=1000, value=int(src["available_litres"]))
                        e_cap = st.number_input("Max Supply Capacity (Litres)", min_value=0, step=1000, value=int(src["max_supply_litres"]))
                        e_ver = st.checkbox("Quality verified (manual flag)", value=bool(src["quality_verified"]))
                    e_notes = st.text_input("Notes", value=src.get("notes") or "")
                    upd_btn = st.form_submit_button("Save Source Updates", type="primary")
                    if upd_btn:
                        if not normalize_text(e_name) or not normalize_text(e_loc):
                            st.error("Source name and location are required.")
                        else:
                            update_water_source(
                                edit_id, e_name, e_loc, int(e_avail),
                                int(e_cap), float(e_dist), bool(e_ver), e_notes, user,
                            )
                            set_flash("success", f"Updated **WS-{edit_id:03d} ({normalize_text(e_name)})**.")
                            st.rerun()

        with tab_del:
            if not sources:
                st.info("No sources available to delete.")
            else:
                del_id = st.selectbox(
                    "Choose source to delete",
                    [s["id"] for s in sources],
                    format_func=lambda sid: next(
                        f"WS-{s['id']:03d} — {s['name']} ({s['location']})"
                        for s in sources if s["id"] == sid
                    ),
                    key="del_source_picker",
                )
                confirm_del = st.checkbox("I confirm I want to permanently delete this source.")
                if st.button("Delete Selected Source"):
                    if not confirm_del:
                        st.warning("Please tick the confirmation checkbox first.")
                    else:
                        delete_water_source(del_id, user)
                        set_flash("success", f"Deleted source **WS-{del_id:03d}**.")
                        st.rerun()

    # ------------------------------------------------------------------
    # SMART SOURCE MATCHING & PROPOSAL SUBMISSION
    # ------------------------------------------------------------------
    elif active == "matching":
        dashboard_header(
            t("source_matching", lang),
            "Match demand against verified demo sources and submit allocation plans for Higher Authority approval.",
            "Authority Officer",
        )
        st.info(
            "Decision-support only: Suggestions are calculated from verified-flagged demo sources sorted "
            "by manually entered distance (KM). Submitting a proposal does **not** automatically dispatch tankers."
        )

        open_areas = sorted({c["area_norm"] for c in complaints if c["status"] not in ("Resolved", "Verified")})
        c1, c2 = st.columns([1.4, 1])
        with c1:
            area_input = st.text_input(
                "Target Area",
                value=open_areas[0] if open_areas else "",
                placeholder="e.g. Kukatpally",
                help="Open complaint areas: " + (", ".join(open_areas) if open_areas else "none"),
            )
        with c2:
            demand_input = st.number_input("Required Water (Litres)", min_value=0, step=1000, value=60000)

        if st.button("Run Source Matching", type="primary"):
            if not normalize_text(area_input) or demand_input <= 0:
                st.error("Please enter a target area and demand greater than zero.")
            else:
                st.session_state["officer_last_match"] = {
                    "area": normalize_text(area_input),
                    "result": match_water_sources(sources, int(demand_input)),
                }

        match_state = st.session_state.get("officer_last_match")
        if match_state:
            res = match_state["result"]
            target_area = match_state["area"]

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Requested Demand (L)", f"{res['demand']:,}")
            m2.metric("Suggested Supply (L)", f"{res['suggested_total']:,}")
            m3.metric("Coverage", f"{res['coverage_pct']}%")
            m4.metric("Unmet Demand (L)", f"{res['shortfall']:,}")

            if res["recommendations"]:
                rec_df = pd.DataFrame(res["recommendations"])
                st.markdown(f"#### Suggested Allocation Plan for {target_area}")
                st.dataframe(rec_df.drop(columns=["source_id"], errors="ignore"), width="stretch", hide_index=True)

                ch1, ch2 = st.columns(2)
                with ch1:
                    fig_bar = px.bar(
                        pd.DataFrame(
                            {
                                "Metric": ["Demand", "Suggested Supply", "Shortfall"],
                                "Litres": [res["demand"], res["suggested_total"], res["shortfall"]],
                            }
                        ),
                        x="Metric",
                        y="Litres",
                        color="Metric",
                        color_discrete_map={"Demand": "#0284C7", "Suggested Supply": "#10B981", "Shortfall": "#EF4444"},
                        title="Demand vs Available Contribution (L)",
                    )
                    fig_bar.update_layout(showlegend=False, height=300, margin=dict(l=20, r=20, t=42, b=20))
                    st.plotly_chart(fig_bar, width="stretch")
                with ch2:
                    fig_src = px.bar(
                        rec_df,
                        x="Source",
                        y="Suggested Litres",
                        color="Source",
                        title="Contribution by Verified Source (L)",
                    )
                    fig_src.update_layout(showlegend=False, height=300, margin=dict(l=20, r=20, t=42, b=20))
                    st.plotly_chart(fig_src, width="stretch")

                if res["shortfall"] > 0:
                    st.warning(
                        f"Available verified demo supply is insufficient by **{res['shortfall']:,} L**. "
                        "Consider supplemental sources or phased rationing notes when submitting."
                    )
                else:
                    st.success("Verified demo sources can meet the requested planning demand.")

                with st.form("submit_proposal_form"):
                    officer_note = st.text_area(
                        "Officer Note for Higher Authority Approval",
                        placeholder="Explain priority, affected households, or shortfall mitigation plan.",
                    )
                    submit_prop = st.form_submit_button("Submit Allocation Proposal for Approval", type="primary")
                    if submit_prop:
                        created = create_allocation_proposal(
                            area=target_area,
                            requested_litres=res["demand"],
                            suggested_litres=res["suggested_total"],
                            shortfall_litres=res["shortfall"],
                            recommendations=res["recommendations"],
                            officer_note=officer_note,
                            actor=user,
                        )
                        st.session_state.pop("officer_last_match", None)
                        set_flash(
                            "success",
                            f"Proposal **{created['proposal_code']}** submitted to Higher Authority for review.",
                        )
                        st.rerun()
            else:
                st.warning("No verified demo sources with positive capacity are available.")

            if res["excluded"]:
                with st.expander(f"Excluded Sources ({len(res['excluded'])})"):
                    st.dataframe(pd.DataFrame(res["excluded"]), width="stretch", hide_index=True)

    # ------------------------------------------------------------------
    # ANALYTICS (PLOTLY)
    # ------------------------------------------------------------------
    elif active == "analytics":
        dashboard_header(
            t("analytics", lang),
            "Live charts calculated directly from your SQLite prototype database.",
            "Authority Officer",
        )
        if not complaints and not sources:
            empty_state("Not enough data yet", "Add complaints or water sources to view analytics.")
            return

        r1c1, r1c2 = st.columns(2)
        with r1c1:
            if complaints:
                area_counts = (
                    pd.Series([c["area_norm"] for c in complaints])
                    .value_counts()
                    .reset_index()
                )
                area_counts.columns = ["Area", "Complaints"]
                fig_area = px.bar(
                    area_counts,
                    x="Area",
                    y="Complaints",
                    color="Complaints",
                    color_continuous_scale="Blues",
                    title="Area-wise Complaints",
                )
                fig_area.update_layout(height=340, margin=dict(l=20, r=20, t=45, b=20))
                st.plotly_chart(fig_area, width="stretch")
        with r1c2:
            if complaints:
                status_counts = (
                    pd.Series([c["status"] for c in complaints])
                    .value_counts()
                    .reset_index()
                )
                status_counts.columns = ["Status", "Count"]
                fig_status = px.pie(
                    status_counts,
                    names="Status",
                    values="Count",
                    hole=0.5,
                    color="Status",
                    color_discrete_map={
                        "Pending": "#F59E0B",
                        "In Progress": "#0284C7",
                        "Resolved": "#10B981",
                        "Verified": "#0D9488",
                    },
                    title="Complaint Status Breakdown",
                )
                fig_status.update_layout(height=340, margin=dict(l=20, r=20, t=45, b=20))
                st.plotly_chart(fig_status, width="stretch")

        r2c1, r2c2 = st.columns(2)
        with r2c1:
            open_demand = sum(c["required_litres"] for c in complaints if c["status"] not in ("Resolved", "Verified"))
            verified_usable = sum(s["usable_litres"] for s in sources if s["quality_verified"])
            all_avail = sum(s["available_litres"] for s in sources)
            fig_ds = go.Figure(
                data=[
                    go.Bar(
                        name="Litres",
                        x=["Open Reported Demand", "Verified Usable Supply", "Total Demo Stock"],
                        y=[open_demand, verified_usable, all_avail],
                        marker_color=["#EF4444", "#0D9488", "#0284C7"],
                    )
                ]
            )
            fig_ds.update_layout(
                title="Water Demand vs Available Supply (Litres)",
                height=340,
                margin=dict(l=20, r=20, t=45, b=20),
            )
            st.plotly_chart(fig_ds, width="stretch")

        with r2c2:
            dates = []
            for c in complaints:
                dt = parse_timestamp(c["created_at"])
                if dt:
                    dates.append(dt.date())
            if dates:
                trend_mode = st.radio("Trend Granularity", ["Daily", "Weekly"], horizontal=True, key="trend_gran")
                s_dates = pd.Series(pd.to_datetime(dates))
                if trend_mode == "Daily":
                    trend_df = s_dates.dt.strftime("%Y-%m-%d").value_counts().sort_index().reset_index()
                else:
                    trend_df = s_dates.dt.to_period("W").astype(str).value_counts().sort_index().reset_index()
                trend_df.columns = ["Period", "Complaints"]
                fig_tr = px.line(
                    trend_df,
                    x="Period",
                    y="Complaints",
                    markers=True,
                    title=f"{trend_mode} Complaint Trend",
                )
                fig_tr.update_traces(line_color="#0284C7", marker_size=8)
                fig_tr.update_layout(height=300, margin=dict(l=20, r=20, t=45, b=20))
                st.plotly_chart(fig_tr, width="stretch")
            else:
                st.caption("No parseable timestamps available for trend charts.")
