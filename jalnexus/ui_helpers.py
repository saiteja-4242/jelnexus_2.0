"""Shared authenticated dashboard shell, flash messages, and notification bar."""

import streamlit as st

from jalnexus.auth import logout_user
from jalnexus.config import ROLE_LABELS
from jalnexus.db import get_notifications_for_user, mark_notifications_read
from jalnexus.i18n import t
from jalnexus.router import navigate_to
from jalnexus.styles import brand_logo_html


def set_flash(level: str, message: str) -> None:
    st.session_state["flash"] = (level, message)


def show_flash() -> None:
    flash = st.session_state.pop("flash", None)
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


def render_sidebar_shell(user: dict, nav_items: list[tuple[str, str, str]], default_tab: str) -> str:
    """
    Render a clean SaaS left sidebar with user card, EN/TE toggle,
    unread notifications count, single-click navigation buttons, and sign out.
    Returns active tab key.
    """
    if "lang" not in st.session_state:
        st.session_state["lang"] = "en"
    lang = st.session_state["lang"]

    session_key = f"active_tab_{user['role']}"
    valid_keys = [k for k, _, _ in nav_items]
    if st.session_state.get(session_key) not in valid_keys:
        st.session_state[session_key] = default_tab
    active = st.session_state[session_key]

    initials = "".join(part[0] for part in user["full_name"].split()[:2]).upper() or "U"
    role_label = ROLE_LABELS.get(user["role"], user["role"].title())

    notifs = get_notifications_for_user(user)
    unread_count = sum(1 for n in notifs if not n["is_read"])

    with st.sidebar:
        with st.container(key="jn_sb_brand"):
            b_logo, b_btn = st.columns([0.22, 0.78], gap="small")
            with b_logo:
                st.markdown(
                    f'<div style="padding-top:0.35rem;display:flex;align-items:center;">{brand_logo_html(28)}</div>',
                    unsafe_allow_html=True,
                )
            with b_btn:
                st.button(
                    "JalNexus",
                    key=f"sb_brand_home_{user['role']}",
                    width="stretch",
                    help="Return to your dashboard home",
                    on_click=navigate_to,
                    kwargs={"page": user["role"], "tab": default_tab, "rerun": False},
                )

        st.markdown(
            f"""
            <div class="jn-user-box">
                <div style="display:flex; align-items:center;">
                    <div class="jn-avatar">{initials}</div>
                    <div style="overflow:hidden;">
                        <div style="font-weight:700; font-size:0.9rem; color:#0F172A;
                                    white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                            {user['full_name']}
                        </div>
                        <div style="font-size:0.74rem; color:#0369A1; font-weight:600;">
                            {role_label}
                        </div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Language toggle (English / Telugu)
        new_lang = st.radio(
            "Language / భాష",
            ["en", "te"],
            format_func=lambda x: "English" if x == "en" else "తెలుగు",
            horizontal=True,
            index=0 if lang == "en" else 1,
            key="sidebar_lang_switch",
        )
        if new_lang != lang:
            st.session_state["lang"] = new_lang
            st.rerun()

        st.markdown("<hr style='margin:0.55rem 0;border:none;border-top:1px solid #E2E8F0;'/>", unsafe_allow_html=True)

        active = st.session_state[session_key]
        for tab_key, icon, label in nav_items:
            is_active = tab_key == active
            st.button(
                f"{icon}  {label}",
                key=f"sb_nav_{user['role']}_{tab_key}",
                type="primary" if is_active else "secondary",
                width="stretch",
                on_click=navigate_to,
                kwargs={"page": user["role"], "tab": tab_key, "rerun": False},
            )

        st.markdown("<hr style='margin:0.7rem 0;border:none;border-top:1px solid #E2E8F0;'/>", unsafe_allow_html=True)

        if unread_count > 0:
            st.caption(f"🔔 **{unread_count}** unread notification(s)")

        st.button(
            f"🚪  {t('logout', lang)}",
            width="stretch",
            key=f"sb_logout_{user['role']}",
            on_click=logout_user,
        )

    return st.session_state[session_key]


def render_notifications_panel(user: dict) -> None:
    notifs = get_notifications_for_user(user, limit=15)
    unread = [n for n in notifs if not n["is_read"]]
    if not notifs:
        return
    label = f"🔔 Notifications ({len(unread)} unread)" if unread else f"🔔 Notifications ({len(notifs)})"
    with st.expander(label, expanded=False):
        if unread:
            if st.button("Mark all as read", key=f"mark_read_{user['id']}"):
                mark_notifications_read(user)
                st.rerun()
        for n in notifs:
            badge = "🔵 " if not n["is_read"] else ""
            st.markdown(
                f"{badge}**{n['title']}** — {n['message']}  \n"
                f"<span style='font-size:0.75rem;color:#64748B;'>{n['created_at']}</span>",
                unsafe_allow_html=True,
            )
