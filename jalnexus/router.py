"""
Centralized URL-synced router for JalNexus.

Single source of truth for all public and protected pages:
- Reads/writes `st.query_params` so browser Refresh (F5), direct URLs,
  and Back/Forward navigation work consistently across the entire app.
- Never stores tokens or passwords in URL parameters.
"""

import streamlit as st

PUBLIC_PAGES = ("home", "about", "how", "features", "contact", "login", "signup")
LANDING_SECTIONS = ("home", "about", "how", "features", "contact")
DASHBOARD_PAGES = {
    "citizen": "citizen_dashboard",
    "authority": "authority_dashboard",
    "admin": "admin_dashboard",
}
ROLE_TO_PAGE = {
    "citizen": "citizen",
    "authority": "authority",
    "admin": "admin",
}
VALID_TABS = {
    "citizen": ("overview", "submit", "track", "history", "sources", "profile"),
    "authority": ("overview", "complaints", "sources", "matching", "analytics"),
    "admin": ("overview", "complaints", "officers", "resources", "approvals", "analytics", "users"),
}
ALL_PAGES = PUBLIC_PAGES + tuple(DASHBOARD_PAGES.keys())

ROUTE_TO_PAGE = {
    "login": "login",
    "signup": "signup",
    "citizen_dashboard": "citizen",
    "authority_dashboard": "authority",
    "admin_dashboard": "admin",
}


def resolve_page_from_url() -> tuple[str, str | None]:
    """
    Read and sanitize current URL query params (`?page=...&tab=...`).
    Returns (page_slug, optional_tab_slug).
    """
    raw_page = str(st.query_params.get("page", "")).strip().lower()
    raw_tab = str(st.query_params.get("tab", "")).strip().lower() or None

    # Friendly aliases
    aliases = {
        "": "home",
        "landing": "home",
        "how-it-works": "how",
        "how_it_works": "how",
        "signin": "login",
        "register": "signup",
        "citizen_dashboard": "citizen",
        "authority_dashboard": "authority",
        "admin_dashboard": "admin",
    }
    page = aliases.get(raw_page, raw_page)

    if page not in ALL_PAGES:
        page = "home"

    if page in VALID_TABS:
        if raw_tab not in VALID_TABS[page]:
            raw_tab = "overview"
    else:
        raw_tab = None

    return page, raw_tab


def get_next_target() -> tuple[str | None, str | None]:
    """Read optional `?next=<role_page>&tab=<tab>` preserved across login redirect."""
    nxt = str(st.query_params.get("next", "")).strip().lower()
    tab = str(st.query_params.get("tab", "")).strip().lower() or None
    if nxt in DASHBOARD_PAGES:
        if tab not in VALID_TABS[nxt]:
            tab = "overview"
        return nxt, tab
    return None, None


def sync_session_from_url() -> str:
    """
    Synchronize session state with the current browser URL query params.
    Called once near the top of `app.py` on every run so direct links,
    page refreshes, and Back/Forward history immediately reflect the right view.
    """
    page, tab = resolve_page_from_url()

    # Keep canonical query parameter on explicit unknown/missing values
    if page in LANDING_SECTIONS:
        st.session_state["route"] = "landing"
        st.session_state["landing_section"] = page
    elif page in ("login", "signup"):
        st.session_state["route"] = page
    elif page in DASHBOARD_PAGES:
        st.session_state["route"] = DASHBOARD_PAGES[page]
        if tab:
            st.session_state[f"active_tab_{page}"] = tab

    return page


def navigate_to(
    page: str,
    tab: str | None = None,
    *,
    next_page: str | None = None,
    next_tab: str | None = None,
    rerun: bool = True,
) -> None:
    """
    Central navigation helper used by all Streamlit buttons and redirects.
    Updates both `st.query_params` and `st.session_state` cleanly.
    """
    target = page.strip().lower()
    target = ROUTE_TO_PAGE.get(target, target)
    if target == "landing":
        target = st.session_state.get("landing_section", "home")
    if target not in ALL_PAGES:
        target = "home"

    # Build clean query parameter dictionary (no stale params left behind)
    params: dict[str, str] = {"page": target}
    if target in VALID_TABS:
        chosen_tab = tab if tab in VALID_TABS[target] else "overview"
        params["tab"] = chosen_tab
        st.session_state[f"active_tab_{target}"] = chosen_tab
    elif target == "login" and next_page in DASHBOARD_PAGES:
        params["next"] = next_page
        if next_tab in VALID_TABS[next_page]:
            params["tab"] = next_tab

    st.query_params.clear()
    for k, v in params.items():
        st.query_params[k] = v

    if target in LANDING_SECTIONS:
        st.session_state["route"] = "landing"
        st.session_state["landing_section"] = target
    elif target in ("login", "signup"):
        st.session_state["route"] = target
    elif target in DASHBOARD_PAGES:
        st.session_state["route"] = DASHBOARD_PAGES[target]

    if rerun:
        st.rerun()


def navigate_after_login(user: dict) -> None:
    """Send authenticated user to their role dashboard (honoring `?next=` only if allowed)."""
    role = user["role"]
    allowed_page = ROLE_TO_PAGE.get(role, "home")
    nxt, nxt_tab = get_next_target()
    if nxt == allowed_page:
        navigate_to(allowed_page, tab=nxt_tab, rerun=False)
    else:
        navigate_to(allowed_page, tab="overview", rerun=False)
