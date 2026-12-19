"""
Authentication, bcrypt password hashing, input validation, and role-based access control.

NOTE (Prototype Transparency):
- Passwords are stored strictly as salted bcrypt hashes in SQLite.
- Zero real passwords or secrets are hardcoded in source code.
- For immediate local hackathon testing, prototype Officer / Higher Authority / Citizen
  accounts are bootstrapped on first run using environment variables (if set) or
  randomly generated local passwords saved ONLY to the gitignored file
  `.streamlit/demo_credentials.json`.
"""

import json
import os
import re
import secrets
import time

import bcrypt
import streamlit as st

from jalnexus.config import DEMO_CREDS_PATH, ROLE_LABELS
from jalnexus.db import (
    clean_mobile,
    create_user,
    get_user_by_id,
    get_user_by_identifier,
    log_activity,
    normalize_text,
)
from jalnexus.router import (
    DASHBOARD_PAGES,
    ROLE_TO_PAGE,
    navigate_after_login,
    navigate_to,
    resolve_page_from_url,
)

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 30


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def validate_email(email: str) -> bool:
    return bool(EMAIL_REGEX.match(normalize_text(email)))


def validate_password_strength(password: str) -> tuple[bool, str]:
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return False, "Password must include at least one letter and one number."
    return True, ""


def _generate_prototype_password(prefix: str = "Jn") -> str:
    return f"{prefix}-{secrets.token_urlsafe(6).replace('_', 'A').replace('-', '7')}9"


def _load_saved_demo_creds() -> dict:
    if DEMO_CREDS_PATH.exists():
        try:
            return json.loads(DEMO_CREDS_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _save_demo_creds(creds: dict) -> None:
    try:
        DEMO_CREDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        DEMO_CREDS_PATH.write_text(json.dumps(creds, indent=2), encoding="utf-8")
    except OSError:
        pass


def ensure_prototype_accounts(db_path=None) -> None:
    """
    Create clearly labelled local prototype accounts if they do not yet exist.
    Uses env vars first; otherwise generates random per-install passwords saved
    to the gitignored `.streamlit/demo_credentials.json` file.
    """
    if os.environ.get("JALNEXUS_DISABLE_DEMO_ACCOUNTS", "").lower() in ("1", "true", "yes"):
        return

    saved = _load_saved_demo_creds()
    changed = False

    accounts = [
        {
            "key": "citizen",
            "full_name": "Demo Citizen",
            "email": os.environ.get("JALNEXUS_DEMO_CITIZEN_EMAIL", "citizen.demo@jalnexus.local"),
            "mobile": "9000000001",
            "role": "citizen",
            "area": "Kukatpally",
            "designation": "Resident (Demo)",
            "env_pw": "JALNEXUS_DEMO_CITIZEN_PASSWORD",
        },
        {
            "key": "authority",
            "full_name": "Water Supply Officer (Demo)",
            "email": os.environ.get("JALNEXUS_DEMO_OFFICER_EMAIL", "officer.demo@jalnexus.local"),
            "mobile": "9000000002",
            "role": "authority",
            "area": "West Zone",
            "designation": "Assistant Engineer (Demo)",
            "env_pw": "JALNEXUS_DEMO_OFFICER_PASSWORD",
        },
        {
            "key": "admin",
            "full_name": "District Water Director (Demo)",
            "email": os.environ.get("JALNEXUS_DEMO_ADMIN_EMAIL", "director.demo@jalnexus.local"),
            "mobile": "9000000003",
            "role": "admin",
            "area": "District HQ",
            "designation": "Higher Authority (Demo)",
            "env_pw": "JALNEXUS_DEMO_ADMIN_PASSWORD",
        },
    ]

    for acc in accounts:
        existing = get_user_by_identifier(acc["email"], db_path=db_path) or get_user_by_identifier(
            acc["mobile"], db_path=db_path
        )
        if existing:
            continue
        env_password = os.environ.get(acc["env_pw"])
        plain_pw = env_password if env_password else _generate_prototype_password()
        create_user(
            full_name=acc["full_name"],
            mobile=acc["mobile"],
            email=acc["email"],
            password_hash=hash_password(plain_pw),
            role=acc["role"],
            area=acc["area"],
            designation=acc["designation"],
            is_demo=1,
            db_path=db_path,
        )
        saved[acc["key"]] = {
            "role": acc["role"],
            "email": acc["email"],
            "mobile": acc["mobile"],
            "password": plain_pw,
        }
        changed = True

    if changed:
        _save_demo_creds(saved)


def get_local_demo_credentials() -> dict:
    """Return local gitignored prototype demo credentials (never from source code)."""
    if os.environ.get("JALNEXUS_SHOW_DEMO_HINT", "true").lower() in ("0", "false", "no"):
        return {}
    return _load_saved_demo_creds()


def register_citizen(
    full_name: str,
    mobile: str,
    email: str,
    password: str,
    confirm_password: str,
    area: str,
    db_path=None,
) -> tuple[bool, str, dict | None]:
    name = normalize_text(full_name)
    mob = clean_mobile(mobile)
    mail = normalize_text(email).lower()
    loc = normalize_text(area)

    if not name or len(name) < 2:
        return False, "Please enter your full name.", None
    if not mob.isdigit() or len(mob) != 10:
        return False, "Enter a valid 10-digit mobile number.", None
    if mail and not validate_email(mail):
        return False, "Please enter a valid email address (or leave it blank).", None
    if not loc:
        return False, "Please enter your village, area, or locality.", None
    if password != confirm_password:
        return False, "Passwords do not match.", None
    ok, msg = validate_password_strength(password)
    if not ok:
        return False, msg, None

    if get_user_by_identifier(mob, db_path=db_path):
        return False, "An account with this mobile number already exists.", None
    if mail and get_user_by_identifier(mail, db_path=db_path):
        return False, "An account with this email address already exists.", None

    user_id = create_user(
        full_name=name,
        mobile=mob,
        email=mail or None,
        password_hash=hash_password(password),
        role="citizen",
        area=loc,
        designation="Citizen",
        is_demo=0,
        db_path=db_path,
    )
    user = get_user_by_id(user_id, db_path=db_path)
    log_activity(user, "REGISTER_CITIZEN", "user", f"U-{user_id}", f"Area: {loc}", db_path=db_path)
    return True, "Account created successfully! Welcome to JalNexus.", user


def provision_staff_account(
    full_name: str,
    email: str,
    mobile: str,
    password: str,
    confirm_password: str,
    role: str,
    area: str = "",
    designation: str = "",
    actor: dict | None = None,
    allow_cli_bootstrap: bool = False,
    db_path=None,
) -> tuple[bool, str, dict | None]:
    """
    Create an authorised Authority Officer or Higher Authority account (Gmail + bcrypt).
    Restricted strictly to an authenticated Higher Authority (`admin`) or local CLI bootstrap.
    """
    if role not in ("authority", "admin"):
        return False, "Role must be 'authority' or 'admin'.", None
    if not allow_cli_bootstrap and (not actor or actor.get("role") != "admin"):
        return False, "Only Higher Authority can create Officer or Higher Authority accounts.", None

    name = normalize_text(full_name)
    mail = normalize_text(email).lower()
    mob = clean_mobile(mobile)

    if len(name) < 2:
        return False, "Please enter the full name.", None
    if not mail or not validate_email(mail):
        return False, "Please enter a valid registered email address (e.g. name@gmail.com).", None
    if not mob.isdigit() or len(mob) != 10:
        return False, "Enter a valid 10-digit mobile number.", None
    if password != confirm_password:
        return False, "Passwords do not match.", None
    ok, msg = validate_password_strength(password)
    if not ok:
        return False, msg, None
    if get_user_by_identifier(mail, db_path=db_path):
        return False, "An account with this email already exists.", None
    if get_user_by_identifier(mob, db_path=db_path):
        return False, "An account with this mobile number already exists.", None

    uid = create_user(
        full_name=name,
        mobile=mob,
        email=mail,
        password_hash=hash_password(password),
        role=role,
        area=normalize_text(area) or "District HQ",
        designation=normalize_text(designation) or ROLE_LABELS[role],
        is_demo=0,
        must_change_password=1,
        db_path=db_path,
    )
    created = get_user_by_id(uid, db_path=db_path)
    log_activity(
        actor or created,
        "PROVISION_STAFF_ACCOUNT",
        "user",
        f"U-{uid}",
        f"Role: {role} | Email: {mail}",
        db_path=db_path,
    )
    return (
        True,
        f"Created **{ROLE_LABELS[role]}** account for `{mail}`. "
        "The user will be required to set a private password at first sign-in.",
        created,
    )


def authenticate(identifier: str, password: str, expected_role: str | None = None, db_path=None) -> tuple[bool, str, dict | None]:
    clean_ident = normalize_text(identifier)
    user = get_user_by_identifier(clean_ident, db_path=db_path)
    if not user:
        return (
            False,
            "Invalid email/mobile or password. Verify spelling, avoid extra spaces, "
            "and check the Prototype Demo Accounts panel below if signing in as an Officer or Higher Authority.",
            None,
        )
    if not user.get("is_active", 1):
        return False, "This account is currently disabled. Contact Higher Authority.", None
    if not verify_password(password, user["password_hash"]):
        return (
            False,
            "Invalid email/mobile or password. Verify spelling, avoid extra spaces, "
            "and check the Prototype Demo Accounts panel below if signing in as an Officer or Higher Authority.",
            None,
        )
    if expected_role and user["role"] != expected_role:
        actual_label = ROLE_LABELS.get(user["role"], user["role"])
        expected_label = ROLE_LABELS.get(expected_role, expected_role)
        return (
            False,
            f"This account is registered as **{actual_label}**, not **{expected_label}**. "
            "Please select the matching Portal Role above and sign in again.",
            None,
        )
    log_activity(user, "LOGIN", "user", f"U-{user['id']}", f"Role: {user['role']}", db_path=db_path)
    return True, "Signed in successfully.", user


def get_current_user() -> dict | None:
    uid = st.session_state.get("auth_user_id")
    if not uid:
        return None
    user = get_user_by_id(uid)
    if not user or not user.get("is_active", 1):
        logout_user()
        return None
    return user


def login_user_session(user: dict) -> None:
    for key in (
        "active_tab_citizen",
        "active_tab_authority",
        "active_tab_admin",
        "last_submitted_ticket",
        "officer_last_match",
    ):
        st.session_state.pop(key, None)
    st.session_state["auth_user_id"] = user["id"]
    st.session_state["auth_role"] = user["role"]
    st.session_state["login_failed_count"] = 0
    st.session_state["login_locked_until"] = 0
    navigate_after_login(user)


def logout_user() -> None:
    user = None
    uid = st.session_state.get("auth_user_id")
    if uid:
        user = get_user_by_id(uid)
    if user:
        log_activity(user, "LOGOUT", "user", f"U-{uid}", "")
    for key in (
        "auth_user_id",
        "auth_role",
        "active_tab_citizen",
        "active_tab_authority",
        "active_tab_admin",
        "last_submitted_ticket",
        "officer_last_match",
        "flash",
        "route",
        "landing_section",
    ):
        st.session_state.pop(key, None)
    navigate_to("login", rerun=False)


def check_login_throttle() -> tuple[bool, int]:
    locked_until = st.session_state.get("login_locked_until", 0)
    now = time.time()
    if locked_until and now < locked_until:
        return False, int(locked_until - now)
    return True, 0


def record_failed_login() -> int:
    """Record a failed attempt and return remaining attempts before temporary lockout (0 = now locked)."""
    fails = st.session_state.get("login_failed_count", 0) + 1
    if fails >= MAX_LOGIN_ATTEMPTS:
        st.session_state["login_locked_until"] = time.time() + LOCKOUT_SECONDS
        st.session_state["login_failed_count"] = 0
        return 0
    st.session_state["login_failed_count"] = fails
    return MAX_LOGIN_ATTEMPTS - fails


def reset_staff_password(
    identifier: str,
    new_password: str,
    confirm_password: str,
    actor: dict | None = None,
    allow_cli_bootstrap: bool = False,
    db_path=None,
) -> tuple[bool, str]:
    """
    Authorised password reset for an existing Authority Officer or Higher Authority account.
    Strictly restricted to authenticated Higher Authority (`admin`) or local CLI execution.
    """
    if not allow_cli_bootstrap and (not actor or actor.get("role") != "admin"):
        return False, "Only Higher Authority can reset staff passwords."
    user = get_user_by_identifier(identifier, db_path=db_path)
    if not user:
        return False, "No account found with that email or mobile number."
    if user["role"] not in ("authority", "admin"):
        return False, "This reset tool is restricted to Authority Officer and Higher Authority accounts."
    if new_password != confirm_password:
        return False, "Passwords do not match."
    ok, msg = validate_password_strength(new_password)
    if not ok:
        return False, msg

    from jalnexus.db import update_user_password

    update_user_password(
        user["id"],
        hash_password(new_password),
        must_change_password=1,
        db_path=db_path,
    )
    log_activity(
        actor or user,
        "RESET_STAFF_PASSWORD",
        "user",
        f"U-{user['id']}",
        f"Role: {user['role']} | Email: {user.get('email') or '—'}",
        db_path=db_path,
    )
    return (
        True,
        f"Temporary password set securely for **{ROLE_LABELS[user['role']]}** "
        f"(`{user.get('email') or user['mobile']}`). They must change it on next sign-in.",
    )


def complete_forced_password_change(
    user: dict,
    temp_password: str,
    new_password: str,
    confirm_password: str,
    db_path=None,
) -> tuple[bool, str]:
    if not verify_password(temp_password, user["password_hash"]):
        return False, "Current temporary password is incorrect."
    if new_password == temp_password:
        return False, "New password must be different from the temporary password."
    if new_password != confirm_password:
        return False, "New passwords do not match."
    ok, msg = validate_password_strength(new_password)
    if not ok:
        return False, msg

    from jalnexus.db import update_user_password

    update_user_password(
        user["id"],
        hash_password(new_password),
        must_change_password=0,
        db_path=db_path,
    )
    log_activity(
        user,
        "PASSWORD_CHANGED",
        "user",
        f"U-{user['id']}",
        "Completed mandatory temporary password change",
        db_path=db_path,
    )
    return True, "Password updated successfully! Opening your dashboard..."


def require_role(allowed_roles: tuple[str, ...]) -> dict | None:
    """Server-side RBAC guard called at the top of every protected view."""
    user = get_current_user()
    if not user:
        req_page, req_tab = resolve_page_from_url()
        next_page = req_page if req_page in DASHBOARD_PAGES else None
        navigate_to("login", next_page=next_page, next_tab=req_tab, rerun=True)
        st.stop()
    if user["role"] not in allowed_roles:
        st.error("Access denied: you do not have permission to view this portal.")
        st.button(
            "Return to My Dashboard",
            type="primary",
            key="rbac_return_home",
            on_click=navigate_to,
            kwargs={"page": ROLE_TO_PAGE.get(user["role"], "home"), "tab": "overview", "rerun": False},
        )
        st.stop()

    # Enforce mandatory password change for accounts on a temporary password
    if user.get("must_change_password"):
        st.warning(
            "**Security Action Required:** You signed in with a temporary password. "
            "Set a new private password before accessing the dashboard."
        )
        with st.form("forced_pw_change_form", clear_on_submit=True):
            old_pw = st.text_input("Current Temporary Password", type="password")
            new_pw = st.text_input(
                "New Private Password",
                type="password",
                help="Minimum 8 characters with at least one letter and one number.",
            )
            conf_pw = st.text_input("Confirm New Password", type="password")
            submit_change = st.form_submit_button("Save New Password & Continue", type="primary")
            if submit_change:
                ok, msg = complete_forced_password_change(user, old_pw, new_pw, conf_pw)
                if ok:
                    st.session_state["flash"] = ("success", "Private password saved! Welcome to JalNexus.")
                    st.rerun()
                else:
                    st.error(msg)
        st.button("Sign Out", key="forced_pw_signout", on_click=logout_user)
        st.stop()

    return user
