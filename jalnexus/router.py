"""
Centralized URL-synced router for JalNexus.

Single source of truth for all public and protected pages:
- Reads/writes `st.query_params` so browser Refresh (F5), direct URLs,
  and Back/Forward navigation work consistently across the entire app.
- Never stores tokens or passwords in URL parameters.
- All navigation buttons across public and authenticated portals use
  `navigate_to()` so `st.session_state` is preserved without full reloads.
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

PAGE_ALIASES = {
    "": "home",
    "landing": "home",
    "how-it-works": "how",
    "how_it_works": "how",
    "signin": "login",
    "sign-in": "login",
    "register": "signup",
    "sign-up": "signup",
    "citizen_dashboard": "citizen",
    "authority_dashboard": "authority",
    "admin_dashboard": "admin",
    "officer": "authority",
    "higher_authority": "admin",
}

# Kept for backwards compatibility with any callers importing ROUTE_TO_PAGE
ROUTE_TO_PAGE = {
    "login": "login",
    "signup": "signup",
    "citizen_dashboard": "citizen",
    "authority_dashboard": "authority",
    "admin_dashboard": "admin",
}


def canonicalize_page(raw_page: str | None) -> str:
    """Normalize any page slug or alias into a valid canonical route ID."""
    cleaned = str(raw_page or "").strip().lower()
    mapped = PAGE_ALIASES.get(cleaned, cleaned)
    return mapped if mapped in ALL_PAGES else "home"


def _current_qp_dict() -> dict[str, str]:
    """Snapshot current query params as a simple string dictionary."""
    return {str(k): str(st.query_params.get(k, "")) for k in st.query_params.keys()}


def _write_query_params(params: dict[str, str]) -> None:
    """Replace query params only when they differ from the desired mapping."""
    if _current_qp_dict() == params:
        return
    st.query_params.clear()
    for k, v in params.items():
        st.query_params[k] = v


def resolve_page_from_url() -> tuple[str, str | None]:
    """
    Read and sanitize current URL query params (`?page=...&tab=...`).
    Returns (page_slug, optional_tab_slug).
    """
    raw_page = str(st.query_params.get("page", "")).strip().lower()
    raw_tab = str(st.query_params.get("tab", "")).strip().lower() or None

    page = canonicalize_page(raw_page)

    if page in VALID_TABS:
        if raw_tab not in VALID_TABS[page]:
            raw_tab = "overview"
    else:
        raw_tab = None

    return page, raw_tab


def get_next_target() -> tuple[str | None, str | None]:
    """Read optional `?next=<role_page>&tab=<tab>` preserved across login redirect."""
    raw_next = str(st.query_params.get("next", "")).strip().lower()
    if not raw_next:
        return None, None
    nxt = canonicalize_page(raw_next)
    tab = str(st.query_params.get("tab", "")).strip().lower() or None
    if nxt in DASHBOARD_PAGES:
        if tab not in VALID_TABS[nxt]:
            tab = "overview"
        return nxt, tab
    return None, None


def get_home_route_for_user(user: dict | None) -> tuple[str, str | None]:
    """Return the canonical home destination for the current user (or public home)."""
    if user and user.get("role") in ROLE_TO_PAGE:
        return ROLE_TO_PAGE[user["role"]], "overview"
    return "home", None


def _sync_session_vars(page: str, tab: str | None = None) -> None:
    """Update session-state route and active-tab keys for a canonical page."""
    if page in LANDING_SECTIONS:
        st.session_state["route"] = "landing"
        st.session_state["landing_section"] = page
    elif page in ("login", "signup"):
        st.session_state["route"] = page
    elif page in DASHBOARD_PAGES:
        st.session_state["route"] = DASHBOARD_PAGES[page]
        chosen_tab = tab if tab in VALID_TABS[page] else "overview"
        st.session_state[f"active_tab_{page}"] = chosen_tab


def sync_session_from_url() -> str:
    """
    Synchronize session state with the current browser URL query params.
    Called once near the top of `app.py` on every run so direct links,
    page refreshes, and Back/Forward history immediately reflect the right view.
    Also canonicalizes invalid/aliased URL params cleanly.
    """
    page, tab = resolve_page_from_url()
    _sync_session_vars(page, tab)

    canonical_params: dict[str, str] = {"page": page}
    if page in VALID_TABS:
        canonical_params["tab"] = tab or "overview"
    elif page == "login":
        nxt, nxt_tab = get_next_target()
        if nxt:
            canonical_params["next"] = nxt
            canonical_params["tab"] = nxt_tab or "overview"

    # Canonicalize URL only when query params contain aliases, unknowns, or stale keys
    if _current_qp_dict() != canonical_params:
        _write_query_params(canonical_params)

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
    Prevents duplicate navigation actions when already on the target route/tab.
    """
    raw_target = str(page or "").strip().lower()
    if raw_target == "landing":
        target = canonicalize_page(st.session_state.get("landing_section", "home"))
    else:
        target = canonicalize_page(raw_target)

    # Build clean query parameter dictionary (no stale params left behind)
    params: dict[str, str] = {"page": target}
    chosen_tab: str | None = None
    if target in VALID_TABS:
        chosen_tab = tab if tab in VALID_TABS[target] else "overview"
        params["tab"] = chosen_tab
    elif target == "login" and next_page:
        norm_next = canonicalize_page(next_page)
        if norm_next in DASHBOARD_PAGES:
            params["next"] = norm_next
            params["tab"] = next_tab if next_tab in VALID_TABS[norm_next] else "overview"

    expected_route = (
        "landing"
        if target in LANDING_SECTIONS
        else (DASHBOARD_PAGES[target] if target in DASHBOARD_PAGES else target)
    )
    already_there = (
        _current_qp_dict() == params
        and st.session_state.get("route") == expected_route
        and (
            (target in VALID_TABS and st.session_state.get(f"active_tab_{target}") == chosen_tab)
            or (target in LANDING_SECTIONS and st.session_state.get("landing_section") == target)
            or target in ("login", "signup")
        )
    )
    if already_there:
        return

    _write_query_params(params)
    _sync_session_vars(target, chosen_tab)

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
