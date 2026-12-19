"""Dedicated Citizen Dashboard (strictly scoped to the logged-in citizen's own records)."""

import pandas as pd
import plotly.express as px
import streamlit as st

from jalnexus.auth import (
    hash_password,
    require_role,
    validate_email,
    validate_password_strength,
    verify_password,
)
from jalnexus.config import ISSUE_OPTIONS, STATUS_OPTIONS, URGENCY_OPTIONS
from jalnexus.db import (
    clean_mobile,
    create_complaint,
    find_duplicate_complaints,
    get_complaint_by_ticket,
    get_complaint_history,
    get_user_by_identifier,
    list_complaints,
    list_water_sources,
    normalize_text,
    update_user_password,
    update_user_profile,
)
from jalnexus.i18n import t
from jalnexus.matching import match_water_sources
from jalnexus.router import navigate_to
from jalnexus.styles import dashboard_header, empty_state, status_pill
from jalnexus.ui_helpers import (
    render_notifications_panel,
    render_sidebar_shell,
    set_flash,
    show_flash,
)


def render_citizen_dashboard() -> None:
    user = require_role(("citizen",))
    lang = st.session_state.get("lang", "en")

    nav_items = [
        ("overview", "🏠", t("overview", lang)),
        ("submit", "📝", t("submit_complaint", lang)),
        ("track", "🔍", t("track_complaint", lang)),
        ("history", "📋", t("my_complaints", lang)),
        ("sources", "💧", t("nearby_sources", lang)),
        ("profile", "👤", t("profile", lang)),
    ]
    active = render_sidebar_shell(user, nav_items, "overview")
    show_flash()

    my_complaints = list_complaints(citizen_user_id=user["id"])

    # ------------------------------------------------------------------
    # OVERVIEW
    # ------------------------------------------------------------------
    if active == "overview":
        dashboard_header(
            f"Welcome, {user['full_name']}",
            f"Area: {user.get('area') or 'Not set'} • Private Citizen Workspace",
            "Citizen Portal",
        )
        render_notifications_panel(user)

        total = len(my_complaints)
        pending = sum(1 for c in my_complaints if c["status"] == "Pending")
        in_prog = sum(1 for c in my_complaints if c["status"] == "In Progress")
        resolved = sum(1 for c in my_complaints if c["status"] == "Resolved")
        verified = sum(1 for c in my_complaints if c["status"] == "Verified")

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Total Complaints", total)
        k2.metric(t("pending", lang), pending)
        k3.metric(t("in_progress", lang), in_prog)
        k4.metric(t("resolved", lang), resolved)
        k5.metric("Verified", verified)

        st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
        q1, q2, q3 = st.columns(3)
        with q1:
            st.button(
                f"➕ {t('submit_complaint', lang)}",
                type="primary",
                width="stretch",
                key="citizen_quick_submit",
                on_click=navigate_to,
                kwargs={"page": "citizen", "tab": "submit", "rerun": False},
            )
        with q2:
            st.button(
                f"🔍 {t('track_complaint', lang)}",
                width="stretch",
                key="citizen_quick_track",
                on_click=navigate_to,
                kwargs={"page": "citizen", "tab": "track", "rerun": False},
            )
        with q3:
            st.button(
                f"💧 {t('nearby_sources', lang)}",
                width="stretch",
                key="citizen_quick_sources",
                on_click=navigate_to,
                kwargs={"page": "citizen", "tab": "sources", "rerun": False},
            )

        st.markdown("### Recent Complaints")
        if not my_complaints:
            empty_state(
                "No complaints submitted yet",
                "Use 'Submit Water Complaint' to report a water shortage and receive a Ticket ID.",
            )
        else:
            for comp in my_complaints[:5]:
                delay_html = ' <span class="jn-pill pill-delayed">Delayed &gt;24h</span>' if comp["is_delayed"] else ""
                st.markdown(
                    f"""
                    <div class="jn-card" style="padding:1rem 1.2rem; margin-bottom:0.65rem;">
                        <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
                            <div>
                                <strong>{comp['ticket_id']}</strong> — {comp['area_norm']} · {comp['issue']}
                                <div style="font-size:0.83rem; color:#64748B; margin-top:0.2rem;">
                                    Demand: {comp['required_litres']:,} L · Urgency: {comp['urgency']} · Submitted: {comp['created_at']}
                                </div>
                            </div>
                            <div>{status_pill(comp['status'])}{delay_html}</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # ------------------------------------------------------------------
    # SUBMIT WATER COMPLAINT
    # ------------------------------------------------------------------
    elif active == "submit":
        dashboard_header(
            t("submit_complaint", lang),
            "Report a water shortage and receive a unique Ticket ID for private tracking.",
            "Citizen Portal",
        )
        st.caption(
            "Priority is computed transparently using urgency level, issue category, requested water volume, "
            "and waiting duration. Duplicate open complaints in the same area/issue trigger a warning."
        )

        with st.form("citizen_new_complaint"):
            c1, c2 = st.columns(2)
            with c1:
                issue = st.selectbox(t("category_label", lang), ISSUE_OPTIONS)
                area = st.text_input(
                    t("area_label", lang),
                    value=user.get("area") or "",
                    placeholder="e.g. Kukatpally",
                )
                urgency = st.selectbox(t("urgency_label", lang), URGENCY_OPTIONS, index=0)
            with c2:
                quantity = st.number_input(
                    t("required_litres", lang),
                    min_value=0,
                    step=100,
                    value=1000,
                    help="Typical household: 100–1,000 L/day. Community tank: 5,000–50,000 L.",
                )
                st.text_input("Reporter Name", value=user["full_name"], disabled=True)
                st.text_input("Registered Mobile", value=user["mobile"], disabled=True)

            description = st.text_area(
                t("description_label", lang),
                placeholder="Describe shortage duration, affected households, or nearby landmark.",
            )
            confirm_override = st.checkbox(
                "Confirm if submitting a separate request despite an open complaint warning "
                "or very large demand (> 500,000 L)"
            )
            submitted = st.form_submit_button(t("submit_btn", lang), type="primary", width="stretch")

            if submitted:
                clean_area = normalize_text(area)
                if not clean_area:
                    st.error("Please enter your village, area, or locality.")
                elif quantity <= 0:
                    st.error("Required water quantity must be greater than zero.")
                else:
                    dups = find_duplicate_complaints(user["mobile"], clean_area, issue)
                    very_large = quantity > 500000
                    if (dups or very_large) and not confirm_override:
                        if dups:
                            dup_list = ", ".join(f"{d['ticket_id']} ({d['status']})" for d in dups)
                            st.warning(
                                f"Possible duplicate detected: open complaint(s) already exist for "
                                f"this area/issue (**{dup_list}**). Tick the confirmation checkbox above "
                                "only if this is a separate request."
                            )
                        if very_large:
                            st.warning(
                                f"**{quantity:,} L** is unusually high for a single complaint. "
                                "Double-check for extra digits or tick the confirmation checkbox if intentional."
                            )
                    else:
                        result = create_complaint(
                            citizen_user=user,
                            area=clean_area,
                            issue=issue,
                            urgency=urgency,
                            required_litres=int(quantity),
                            description=description,
                        )
                        set_flash(
                            "success",
                            f"Complaint submitted! Your unique Ticket ID is **{result['ticket_id']}**.",
                        )
                        st.session_state["last_submitted_ticket"] = result["ticket_id"]
                        navigate_to("citizen", tab="track")

    # ------------------------------------------------------------------
    # TRACK COMPLAINT (STRICTLY SCOPED TO THIS CITIZEN)
    # ------------------------------------------------------------------
    elif active == "track":
        dashboard_header(
            t("track_complaint", lang),
            "Track status updates and authority remarks for your own complaints.",
            "Citizen Portal",
        )
        default_ticket = st.session_state.get("last_submitted_ticket", "")
        if not default_ticket and my_complaints:
            default_ticket = my_complaints[0]["ticket_id"]

        tcol, bcol = st.columns([3, 1])
        with tcol:
            ticket_query = st.text_input(
                t("search_ticket", lang),
                value=default_ticket,
                placeholder="e.g. JN-003",
            )
        with bcol:
            st.markdown("<div style='height:1.75rem;'></div>", unsafe_allow_html=True)
            do_search = st.button("Track", type="primary", width="stretch")

        if ticket_query.strip() and (do_search or ticket_query == default_ticket):
            comp = get_complaint_by_ticket(ticket_query, citizen_user_id=user["id"])
            if not comp:
                st.warning(
                    "No matching complaint found under your account. "
                    "For privacy, citizens can only view their own tickets."
                )
            else:
                st.markdown(
                    f"""
                    <div class="jn-card">
                        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                            <div>
                                <h4 style="margin:0;">{comp['ticket_id']} — {comp['area_norm']}</h4>
                                <p style="margin:0.2rem 0 0 0;">{comp['issue']} · Demand: {comp['required_litres']:,} L · Urgency: {comp['urgency']}</p>
                            </div>
                            <div>{status_pill(comp['status'])}</div>
                        </div>
                        <hr style="border:none; border-top:1px solid #E2E8F0; margin:0.85rem 0;"/>
                        <p><strong>Submitted:</strong> {comp['created_at']} &nbsp;|&nbsp;
                           <strong>Last Updated:</strong> {comp['updated_at']} &nbsp;|&nbsp;
                           <strong>Priority Score:</strong> {comp['priority_score']}/100</p>
                        <p style="margin-top:0.4rem;"><strong>Description:</strong> {comp['description'] or 'No description provided.'}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # 4-stage lifecycle progress stepper
                stage = {"Pending": 1, "In Progress": 2, "Resolved": 3, "Verified": 4}.get(comp["status"], 1)
                st.progress(stage / 4.0, text=f"Lifecycle: Pending → In Progress → Resolved → Verified  |  Current: {comp['status']} (Stage {stage} of 4)")
                if comp.get("verification_remark"):
                    if comp["status"] == "Verified":
                        st.success(f"Higher Authority Verification ({comp.get('verified_at') or ''}): {comp['verification_remark']}")
                    else:
                        st.info(f"Latest Higher Authority Note: {comp['verification_remark']}")

                st.markdown("#### Authority Remarks & Status Timeline")
                history = get_complaint_history(comp["id"])
                if history:
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "Time": h["created_at"],
                                    "Status": h["status"],
                                    "Updated By": f"{h['updated_by_name']} ({h['updated_by_role'].title()})",
                                    "Remark": h["remark"],
                                }
                                for h in history
                            ]
                        ),
                        width="stretch",
                        hide_index=True,
                    )
                else:
                    st.caption("No status history recorded yet.")

    # ------------------------------------------------------------------
    # MY COMPLAINTS HISTORY
    # ------------------------------------------------------------------
    elif active == "history":
        dashboard_header(
            t("my_complaints", lang),
            "Complete complaint history linked to your citizen account.",
            "Citizen Portal",
        )
        if not my_complaints:
            empty_state(
                "No complaint history yet",
                "Submitted complaints will appear here with status filters and timelines.",
            )
        else:
            f1, f2 = st.columns([1.2, 2])
            with f1:
                status_filter = st.selectbox("Filter by Status", ["All"] + STATUS_OPTIONS)
            with f2:
                search_text = st.text_input("Search by ticket, area, or issue", placeholder="Type to filter...")

            filtered = [
                c
                for c in my_complaints
                if (status_filter == "All" or c["status"] == status_filter)
                and (
                    not search_text.strip()
                    or search_text.lower() in f"{c['ticket_id']} {c['area_norm']} {c['issue']} {c['description']}".lower()
                )
            ]

            if not filtered:
                empty_state("No matching complaints", "Try clearing your search or status filter.")
            else:
                df = pd.DataFrame(
                    [
                        {
                            "Ticket": c["ticket_id"],
                            "Area": c["area_norm"],
                            "Category": c["issue"],
                            "Urgency": c["urgency"],
                            "Required (L)": c["required_litres"],
                            "Status": c["status"],
                            "Priority": f"{c['priority_score']}/100",
                            "Submitted": c["created_at"],
                            "Updated": c["updated_at"],
                        }
                        for c in filtered
                    ]
                )
                st.dataframe(df, width="stretch", hide_index=True)

                selected_ticket = st.selectbox(
                    "Open Complaint Details",
                    [c["ticket_id"] for c in filtered],
                )
                comp = next(c for c in filtered if c["ticket_id"] == selected_ticket)
                with st.expander(f"Details & Updates for {comp['ticket_id']}", expanded=True):
                    st.markdown(f"**Status:** {status_pill(comp['status'])}", unsafe_allow_html=True)
                    st.write(f"**Description:** {comp['description'] or 'No description provided.'}")
                    st.caption("Priority factors: " + " · ".join(comp["priority_reasons"]))
                    history = get_complaint_history(comp["id"])
                    if history:
                        st.dataframe(
                            pd.DataFrame(
                                [
                                    {
                                        "Time": h["created_at"],
                                        "Status": h["status"],
                                        "By": h["updated_by_name"],
                                        "Remark": h["remark"],
                                    }
                                    for h in history
                                ]
                            ),
                            width="stretch",
                            hide_index=True,
                        )

    # ------------------------------------------------------------------
    # NEARBY WATER SOURCES (PLANNING SUGGESTIONS)
    # ------------------------------------------------------------------
    elif active == "sources":
        dashboard_header(
            t("nearby_sources", lang),
            "Explore planning suggestions from verified demo water sources.",
            "Citizen Portal",
        )
        st.info(
            "Planning Disclaimer: These suggestions filter sources marked verified (demo flag), "
            "sort by manually entered distance (not GPS), and cap allocations by stock & capacity. "
            "They are **not confirmed tanker deliveries** or live municipal supply data."
        )

        sources = list_water_sources()
        c1, c2 = st.columns([1.4, 1])
        with c1:
            target_area = st.text_input("Target Area", value=user.get("area") or "", placeholder="e.g. Kukatpally")
        with c2:
            demand = st.number_input(t("required_litres", lang), min_value=0, step=500, value=10000)

        if st.button("Find Suggested Sources", type="primary"):
            if not normalize_text(target_area):
                st.error("Please enter a target area.")
            elif demand <= 0:
                st.error("Enter a water requirement greater than zero.")
            else:
                res = match_water_sources(sources, int(demand))
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Demand (L)", f"{res['demand']:,}")
                m2.metric("Suggested (L)", f"{res['suggested_total']:,}")
                m3.metric("Coverage", f"{res['coverage_pct']}%")
                m4.metric("Unmet Demand (L)", f"{res['shortfall']:,}")

                if res["recommendations"]:
                    rec_df = pd.DataFrame(res["recommendations"]).drop(columns=["source_id"], errors="ignore")
                    st.markdown(f"#### Suggested Verified Sources for {normalize_text(target_area)}")
                    st.dataframe(rec_df, width="stretch", hide_index=True)

                    fig = px.bar(
                        pd.DataFrame(
                            {
                                "Category": ["Requested Demand", "Suggested Supply", "Unmet Shortfall"],
                                "Litres": [res["demand"], res["suggested_total"], res["shortfall"]],
                            }
                        ),
                        x="Category",
                        y="Litres",
                        color="Category",
                        color_discrete_map={
                            "Requested Demand": "#0284C7",
                            "Suggested Supply": "#10B981",
                            "Unmet Shortfall": "#EF4444",
                        },
                        title="Demand vs Suggested Verified Supply (Litres)",
                    )
                    fig.update_layout(showlegend=False, height=320, margin=dict(l=20, r=20, t=45, b=20))
                    st.plotly_chart(fig, width="stretch")
                else:
                    empty_state(
                        "No verified demo sources available",
                        "Contact local authorities or check back after sources are verified.",
                    )

                if res["shortfall"] > 0:
                    st.warning(
                        f"Insufficient verified demo supply: **{res['shortfall']:,} L** remains unmet."
                    )
                else:
                    st.success("Verified demo sources can cover this planning quantity.")

                if res["excluded"]:
                    with st.expander(f"Excluded Sources ({len(res['excluded'])}) — Safety & Capacity Filter"):
                        st.dataframe(pd.DataFrame(res["excluded"]), width="stretch", hide_index=True)

    # ------------------------------------------------------------------
    # CITIZEN PROFILE
    # ------------------------------------------------------------------
    elif active == "profile":
        dashboard_header(
            t("profile", lang),
            "Manage your personal details and password securely.",
            "Citizen Portal",
        )
        col_p1, col_p2 = st.columns(2, gap="large")
        with col_p1:
            st.markdown("#### Profile Details")
            with st.form("citizen_profile_form"):
                p_name = st.text_input("Full Name", value=user["full_name"])
                p_mobile = st.text_input("Mobile Number", value=user["mobile"])
                p_email = st.text_input("Email Address", value=user.get("email") or "")
                p_area = st.text_input("Area / Location", value=user.get("area") or "")
                save_prof = st.form_submit_button("Save Profile", type="primary")
                if save_prof:
                    mob = clean_mobile(p_mobile)
                    mail = normalize_text(p_email).lower()
                    if len(normalize_text(p_name)) < 2:
                        st.error("Enter a valid full name.")
                    elif not mob.isdigit() or len(mob) != 10:
                        st.error("Enter a valid 10-digit mobile number.")
                    elif mail and not validate_email(mail):
                        st.error("Enter a valid email address or leave it blank.")
                    else:
                        dup_mob = get_user_by_identifier(mob)
                        dup_mail = get_user_by_identifier(mail) if mail else None
                        if dup_mob and dup_mob["id"] != user["id"]:
                            st.error("That mobile number is already used by another account.")
                        elif dup_mail and dup_mail["id"] != user["id"]:
                            st.error("That email is already used by another account.")
                        else:
                            update_user_profile(user["id"], p_name, mail or None, mob, p_area)
                            set_flash("success", "Profile updated successfully!")
                            st.rerun()

        with col_p2:
            st.markdown("#### Change Password")
            with st.form("citizen_pw_form", clear_on_submit=True):
                old_pw = st.text_input("Current Password", type="password")
                new_pw = st.text_input("New Password", type="password")
                conf_pw = st.text_input("Confirm New Password", type="password")
                save_pw = st.form_submit_button("Update Password")
                if save_pw:
                    if not verify_password(old_pw, user["password_hash"]):
                        st.error("Current password is incorrect.")
                    elif new_pw != conf_pw:
                        st.error("New passwords do not match.")
                    else:
                        ok, msg = validate_password_strength(new_pw)
                        if not ok:
                            st.error(msg)
                        else:
                            update_user_password(user["id"], hash_password(new_pw))
                            st.success("Password updated securely with bcrypt.")
