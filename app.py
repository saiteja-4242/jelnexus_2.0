"""
JalNexus – Smart Water Shortage Support & Distribution System
Main application entry point with centralized URL-synced routing and RBAC.
"""

import streamlit as st

from jalnexus.auth import ensure_prototype_accounts, get_current_user
from jalnexus.db import init_db
from jalnexus.router import (
    DASHBOARD_PAGES,
    LANDING_SECTIONS,
    ROLE_TO_PAGE,
    navigate_to,
    resolve_page_from_url,
    sync_session_from_url,
)
from jalnexus.styles import inject_global_styles
from jalnexus.views.admin import render_admin_dashboard
from jalnexus.views.auth_pages import render_login_page, render_signup_page
from jalnexus.views.authority import render_authority_dashboard
from jalnexus.views.citizen import render_citizen_dashboard
from jalnexus.views.landing import render_landing_page

# Resolve canonical page from URL BEFORE setting layout so sidebar state matches immediately
url_page, url_tab = resolve_page_from_url()
is_public = url_page not in DASHBOARD_PAGES

st.set_page_config(
    page_title="JalNexus – Smart Water Shortage Support Platform",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="collapsed" if is_public else "expanded",
)

# Safe idempotent database migration + prototype bootstrap accounts
init_db()
ensure_prototype_accounts()

# Sync session state strictly from URL (single source of truth for Refresh & Back/Forward)
active_page = sync_session_from_url()

# Apply unified SaaS styles
inject_global_styles(public_page=active_page not in DASHBOARD_PAGES)

# Check current authenticated user
current_user = get_current_user()

# If authenticated user visits login/signup, redirect cleanly to their role dashboard
if current_user and active_page in ("login", "signup"):
    target_page = ROLE_TO_PAGE.get(current_user["role"], "home")
    navigate_to(target_page, tab="overview", rerun=True)

# Route dispatcher (protected views also enforce require_role() server-side)
if active_page in LANDING_SECTIONS:
    render_landing_page()
elif active_page == "login":
    render_login_page()
elif active_page == "signup":
    render_signup_page()
elif active_page == "citizen":
    render_citizen_dashboard()
elif active_page == "authority":
    render_authority_dashboard()
elif active_page == "admin":
    render_admin_dashboard()
else:
    navigate_to("home", rerun=True)
