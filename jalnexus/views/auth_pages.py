"""Dedicated Citizen Sign Up and Role-Based Login pages."""

import streamlit as st

from jalnexus.auth import (
    authenticate,
    check_login_throttle,
    get_local_demo_credentials,
    login_user_session,
    record_failed_login,
    register_citizen,
)
from jalnexus.config import ROLE_LABELS
from jalnexus.router import get_next_target, navigate_to
from jalnexus.views.landing import render_public_navbar


def render_login_page() -> None:
    render_public_navbar("login")

    _, center, _ = st.columns([0.9, 2.2, 0.9])
    with center:
        st.markdown(
            """
            <div style="text-align:center; margin-bottom:1.1rem;">
                <span class="jn-pill pill-role">Role-Based Secure Sign In</span>
                <h1 class="jn-section-title" style="margin-top:0.5rem;">Sign in to JalNexus</h1>
                <p style="color:#64748B; font-size:0.94rem; margin:0;">
                    Select your portal role and sign in with your registered email or mobile number.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        allowed, wait_secs = check_login_throttle()
        if not allowed:
            st.error(
                f"Too many failed attempts. Login is temporarily locked for **{wait_secs} second(s)**. "
                "Wait for the cooldown to finish, then double-check your Portal Role, email/mobile, and password."
            )
            if st.button("Refresh Cooldown Status", key="refresh_lockout"):
                st.rerun()

        nxt_page, nxt_tab = get_next_target()
        if nxt_page:
            st.info(f"Please sign in to continue to **{nxt_page.title()}** ({nxt_tab or 'overview'}).")

        with st.form("login_form"):
            role_choice = st.selectbox(
                "Portal Role",
                ["citizen", "authority", "admin"],
                format_func=lambda r: ROLE_LABELS[r],
                help="Select the exact role assigned to your account. Self-registered accounts use Citizen.",
            )
            identifier = st.text_input(
                "Email or 10-digit Mobile Number",
                placeholder="e.g. director.demo@jalnexus.local or 9876543210",
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your exact password (no leading/trailing spaces)",
            )
            submitted = st.form_submit_button("Sign In", type="primary", width="stretch", disabled=not allowed)

            if submitted:
                if not allowed:
                    st.error(f"Temporarily locked. Please wait {wait_secs}s before retrying.")
                elif not identifier.strip() or not password:
                    st.error("Please enter both your email/mobile and password.")
                else:
                    ok, msg, user = authenticate(
                        identifier.strip(),
                        password,
                        expected_role=role_choice,
                    )
                    if ok and user:
                        login_user_session(user)
                        st.session_state["flash"] = ("success", f"Welcome back, {user['full_name']}!")
                        st.rerun()
                    else:
                        left = record_failed_login()
                        if left == 0:
                            st.error(
                                f"{msg}  \n**Too many failed attempts — login temporarily locked for 30 seconds.**"
                            )
                        else:
                            st.error(f"{msg}  \n*{left} attempt(s) remaining before temporary cooldown.*")

        c1, c2 = st.columns(2)
        with c1:
            st.button(
                "New citizen? Create Account",
                width="stretch",
                key="login_to_signup",
                on_click=navigate_to,
                kwargs={"page": "signup", "rerun": False},
            )
        with c2:
            st.button(
                "← Back to Home",
                width="stretch",
                key="login_to_home",
                on_click=navigate_to,
                kwargs={"page": "home", "rerun": False},
            )

        demo_creds = get_local_demo_credentials()
        if demo_creds:
            with st.expander("Optional Local Testing Accounts (Prototype Only — Not for Production)", expanded=False):
                st.caption(
                    "Do not use demo accounts as final authentication. Provision real official Gmail "
                    "Higher Authority & Officer accounts via `python manage_accounts.py create-admin` "
                    "or inside **Users & Access** (admin only). Local test credentials below are "
                    "stored only in the gitignored `.streamlit/demo_credentials.json` file."
                )
                for key, label in (
                    ("citizen", "Citizen"),
                    ("authority", "Authority Officer"),
                    ("admin", "Higher Authority"),
                ):
                    info = demo_creds.get(key)
                    if info:
                        st.markdown(f"**{label}** *(select `{label}` in Portal Role)*")
                        c_e, c_m, c_p = st.columns([1.5, 0.95, 1.0])
                        with c_e:
                            st.caption("Email")
                            st.code(info["email"], language=None)
                        with c_m:
                            st.caption("Mobile")
                            st.code(info["mobile"], language=None)
                        with c_p:
                            st.caption("Password")
                            st.code(info["password"], language=None)
                st.caption(
                    "To create or reset your own real Gmail **Higher Authority** / **Officer** account "
                    "from the terminal: `python manage_accounts.py create-admin` or "
                    "`python manage_accounts.py reset-password`."
                )
        else:
            st.caption(
                "Note: Local demo credentials file is hidden or missing. Authorised officers and "
                "Higher Authority accounts must sign in with credentials provisioned via "
                "`python manage_accounts.py create-admin` or environment variables."
            )


def render_signup_page() -> None:
    render_public_navbar("signup")

    _, center, _ = st.columns([0.85, 2.3, 0.85])
    with center:
        st.markdown(
            """
            <div style="text-align:center; margin-bottom:1.1rem;">
                <span class="jn-pill pill-verified">Citizen Registration</span>
                <h1 class="jn-section-title" style="margin-top:0.5rem;">Create your Citizen Account</h1>
                <p style="color:#64748B; font-size:0.94rem; margin:0;">
                    Report water shortages, get unique ticket IDs, and track updates privately.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.form("citizen_signup_form"):
            col1, col2 = st.columns(2)
            with col1:
                full_name = st.text_input("Full Name *", placeholder="e.g. Ravi Kumar")
                mobile = st.text_input(
                    "Mobile Number (10 digits) *",
                    placeholder="e.g. 9876543210",
                    max_chars=13,
                )
                area = st.text_input(
                    "Area / Village / Location *",
                    placeholder="e.g. Kukatpally",
                )
            with col2:
                email = st.text_input(
                    "Email Address (optional)",
                    placeholder="e.g. ravi@example.com",
                )
                password = st.text_input(
                    "Password *",
                    type="password",
                    help="At least 8 characters with at least one letter and one number.",
                )
                confirm_password = st.text_input(
                    "Confirm Password *",
                    type="password",
                )

            st.caption(
                "Prototype note: SMS/OTP verification is not enabled in this local prototype. "
                "Your password is securely hashed using bcrypt. Authority Officer & Higher Authority "
                "accounts cannot be self-registered."
            )
            submitted = st.form_submit_button("Create Citizen Account", type="primary", width="stretch")

            if submitted:
                ok, msg, user = register_citizen(
                    full_name=full_name,
                    mobile=mobile,
                    email=email,
                    password=password,
                    confirm_password=confirm_password,
                    area=area,
                )
                if ok and user:
                    login_user_session(user)
                    st.session_state["flash"] = ("success", msg)
                    st.rerun()
                else:
                    st.error(msg)

        c1, c2 = st.columns(2)
        with c1:
            st.button(
                "Already registered? Sign In",
                width="stretch",
                key="signup_to_login",
                on_click=navigate_to,
                kwargs={"page": "login", "rerun": False},
            )
        with c2:
            st.button(
                "← Back to Home",
                width="stretch",
                key="signup_to_home",
                on_click=navigate_to,
                kwargs={"page": "home", "rerun": False},
            )
