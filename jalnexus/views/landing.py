"""Professional public SaaS landing page for JalNexus."""

import streamlit as st

from jalnexus.auth import get_current_user, logout_user, validate_email
from jalnexus.config import APP_NAME, APP_TAGLINE
from jalnexus.db import get_public_stats, normalize_text, save_contact_message
from jalnexus.router import ROLE_TO_PAGE, navigate_to
from jalnexus.styles import brand_logo_html


def _hero_svg_illustration() -> str:
    return """
    <div style="background:rgba(255,255,255,0.10); border:1px solid rgba(255,255,255,0.22);
                border-radius:18px; padding:1.25rem; backdrop-filter:blur(6px);">
      <svg viewBox="0 0 420 290" width="100%" xmlns="http://www.w3.org/2000/svg" aria-label="JalNexus Water Network Visual">
        <defs>
          <linearGradient id="pipeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#7DD3FC" stop-opacity="0.95"/>
            <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.85"/>
          </linearGradient>
          <linearGradient id="dropCard" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="#38BDF8"/>
            <stop offset="100%" stop-color="#0284C7"/>
          </linearGradient>
        </defs>
        <!-- Subtle grid -->
        <g stroke="rgba(255,255,255,0.10)" stroke-width="1">
          <line x1="20" y1="60" x2="400" y2="60"/>
          <line x1="20" y1="120" x2="400" y2="120"/>
          <line x1="20" y1="180" x2="400" y2="180"/>
          <line x1="20" y1="240" x2="400" y2="240"/>
          <line x1="100" y1="20" x2="100" y2="270"/>
          <line x1="210" y1="20" x2="210" y2="270"/>
          <line x1="320" y1="20" x2="320" y2="270"/>
        </g>
        <!-- Flow links -->
        <path d="M90 85 C150 85, 150 145, 210 145" fill="none" stroke="url(#pipeGrad)" stroke-width="4" stroke-dasharray="8 5"/>
        <path d="M90 215 C150 215, 150 145, 210 145" fill="none" stroke="url(#pipeGrad)" stroke-width="4" stroke-dasharray="8 5"/>
        <path d="M210 145 C270 145, 270 78, 330 78" fill="none" stroke="#BAE6FD" stroke-width="4"/>
        <path d="M210 145 C270 145, 270 145, 330 145" fill="none" stroke="#FFFFFF" stroke-width="4"/>
        <path d="M210 145 C270 145, 270 218, 330 218" fill="none" stroke="#FDE68A" stroke-width="3.5" stroke-dasharray="6 4"/>
        <!-- Source Nodes -->
        <rect x="24" y="54" width="108" height="60" rx="12" fill="rgba(255,255,255,0.95)"/>
        <text x="38" y="78" fill="#0369A1" font-size="11" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">VERIFIED SOURCE</text>
        <text x="38" y="98" fill="#0F172A" font-size="13" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">Reservoir A</text>
        <rect x="24" y="185" width="108" height="60" rx="12" fill="rgba(255,255,255,0.95)"/>
        <text x="38" y="209" fill="#0F766E" font-size="11" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">VERIFIED SOURCE</text>
        <text x="38" y="229" fill="#0F172A" font-size="13" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">Tank B</text>
        <!-- Central JalNexus Hub -->
        <circle cx="210" cy="145" r="42" fill="url(#dropCard)" stroke="#FFFFFF" stroke-width="4"/>
        <path d="M210 120 C210 120 194 139 194 150 C194 159.2 201.2 166.5 210 166.5 C218.8 166.5 226 159.2 226 150 C226 139 210 120 210 120Z" fill="#FFFFFF"/>
        <text x="210" y="204" text-anchor="middle" fill="#FFFFFF" font-size="12" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">JalNexus Match</text>
        <!-- Zone Cards -->
        <rect x="304" y="50" width="96" height="52" rx="11" fill="rgba(220,252,231,0.96)"/>
        <text x="316" y="72" fill="#15803D" font-size="10.5" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">RESOLVED</text>
        <text x="316" y="90" fill="#0F172A" font-size="12" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">Zone North</text>
        <rect x="304" y="119" width="96" height="52" rx="11" fill="rgba(219,234,254,0.96)"/>
        <text x="316" y="141" fill="#1D4ED8" font-size="10.5" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">IN PROGRESS</text>
        <text x="316" y="159" fill="#0F172A" font-size="12" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">Zone West</text>
        <rect x="304" y="191" width="96" height="52" rx="11" fill="rgba(254,243,199,0.96)"/>
        <text x="316" y="213" fill="#B45309" font-size="10.5" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">PRIORITY</text>
        <text x="316" y="231" fill="#0F172A" font-size="12" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">Zone Central</text>
        <!-- Footnote -->
        <text x="210" y="276" text-anchor="middle" fill="#BAE6FD" font-size="10.5" font-weight="600" font-family="Plus Jakarta Sans, sans-serif">
          Conceptual flow diagram • Decision-support planning prototype
        </text>
      </svg>
    </div>
    """


def render_public_navbar(active_page: str = "home") -> None:
    """
    Consistent global SaaS navigation bar rendered on every public page
    (Home, About, How It Works, Features, Contact, Login, Sign Up).
    Uses native Streamlit buttons routed through `navigate_to()` so:
      - Zero full-page reloads (preserves `st.session_state`, login session, and lockout timers).
      - Clicking the JalNexus logo returns to Home (or role dashboard when signed in).
      - URL query params stay synced for Refresh and browser Back/Forward history.
      - Single centralized navigation mechanism across the entire application.
    """
    current_user = get_current_user()
    nav_links = [
        ("home", "Home"),
        ("about", "About"),
        ("how", "How It Works"),
        ("features", "Features"),
        ("contact", "Contact"),
    ]

    with st.container(key="jn_navbar_bar"):
        brand_col, links_col, actions_col = st.columns([1.35, 3.35, 1.55], gap="small")

        with brand_col:
            with st.container(key="jn_nav_brand"):
                l_col, t_col = st.columns([0.28, 0.72], gap="small")
                with l_col:
                    st.markdown(
                        f'<div style="display:flex;align-items:center;height:38px;">{brand_logo_html(28)}</div>',
                        unsafe_allow_html=True,
                    )
                with t_col:
                    brand_target = ROLE_TO_PAGE.get(current_user["role"], "home") if current_user else "home"
                    brand_tab = "overview" if current_user else None
                    st.button(
                        "JalNexus",
                        key="pub_nav_brand",
                        width="stretch",
                        help="Return to Home",
                        on_click=navigate_to,
                        kwargs={"page": brand_target, "tab": brand_tab, "rerun": False},
                    )

        with links_col:
            with st.container(key="jn_nav_links"):
                l_cols = st.columns([0.85, 0.85, 1.25, 0.98, 0.95], gap="small")
                for col, (slug, label) in zip(l_cols, nav_links):
                    is_active = active_page == slug
                    with col:
                        st.button(
                            label,
                            key=f"pub_nav_{slug}",
                            type="primary" if is_active else "secondary",
                            width="stretch",
                            on_click=navigate_to,
                            kwargs={"page": slug, "rerun": False},
                        )

        with actions_col:
            with st.container(key="jn_nav_actions"):
                a1, a2 = st.columns(2, gap="small")
                if current_user:
                    with a1:
                        st.button(
                            "Dashboard",
                            key="pub_nav_dashboard",
                            type="primary",
                            width="stretch",
                            on_click=navigate_to,
                            kwargs={
                                "page": ROLE_TO_PAGE.get(current_user["role"], "home"),
                                "tab": "overview",
                                "rerun": False,
                            },
                        )
                    with a2:
                        st.button(
                            "Sign Out",
                            key="pub_nav_logout",
                            type="secondary",
                            width="stretch",
                            on_click=logout_user,
                        )
                else:
                    with a1:
                        st.button(
                            "Login",
                            key="pub_nav_login",
                            type="secondary",
                            width="stretch",
                            on_click=navigate_to,
                            kwargs={"page": "login", "rerun": False},
                        )
                    with a2:
                        st.button(
                            "Sign Up",
                            key="pub_nav_signup",
                            type="primary",
                            width="stretch",
                            on_click=navigate_to,
                            kwargs={"page": "signup", "rerun": False},
                        )


def render_landing_page() -> None:
    section = st.session_state.get("landing_section", "home")
    render_public_navbar(section)

    stats = get_public_stats()

    # Optional jump focus helper banner when clicking About / How It Works / Features / Contact
    section_labels = {
        "about": "Showing: About JalNexus (Problem & Solution)",
        "how": "Showing: How JalNexus Works",
        "features": "Showing: Key Features & Role Benefits",
        "contact": "Showing: Contact & Inquiries",
    }

    # HERO SECTION
    if section == "home":
        st.markdown('<div class="jn-hero">', unsafe_allow_html=True)
        h_left, h_right = st.columns([1.22, 1.0], gap="large")
        with h_left:
            st.markdown(
                '<span class="jn-eyebrow">💧 Smart Water Management Platform • Hackathon Prototype</span>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<h1 class="jn-hero-title">Smart Water Shortage Support &amp; Distribution Planning</h1>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<p class="jn-hero-tagline">{APP_TAGLINE}</p>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<p class="jn-hero-sub">Replace scattered phone calls and paper logs with structured '
                'citizen reporting, transparent priority scoring, verified water-source matching, '
                'and multi-level authority approval workflows.</p>',
                unsafe_allow_html=True,
            )
            c1, c2 = st.columns([1, 1.2])
            with c1:
                st.button(
                    "Get Started",
                    type="primary",
                    key="hero_cta_start",
                    width="stretch",
                    on_click=navigate_to,
                    kwargs={"page": "signup", "rerun": False},
                )
            with c2:
                st.button(
                    "Explore How It Works",
                    key="hero_cta_how",
                    width="stretch",
                    on_click=navigate_to,
                    kwargs={"page": "how", "rerun": False},
                )
        with h_right:
            st.markdown(_hero_svg_illustration(), unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # REAL DATABASE-BACKED STATS STRIP (ZERO FAKE NUMBERS)
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Registered Sources", f"{stats['total_sources']}", "Demo database")
        s2.metric("Verified Sources", f"{stats['verified_sources']}", "Safety-flagged")
        s3.metric("Complaints Logged", f"{stats['total_complaints']}", f"{stats['resolved_complaints']} resolved")
        s4.metric("Usable Verified Supply", f"{stats['usable_verified_litres']:,.0f} L", "Capacity-capped")
        st.caption(
            "All figures above come directly from this application's local SQLite prototype database "
            "(demo source records, not live government statistics)."
        )
    else:
        st.info(section_labels.get(section, "Welcome to JalNexus"))
        st.button(
            "← Back to Home",
            key="section_back_home",
            on_click=navigate_to,
            kwargs={"page": "home", "rerun": False},
        )

    # THE PROBLEM & SOLUTION
    if section in ("home", "about"):
        st.markdown("<div style='height:1.4rem;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="jn-section-kicker">The Water Shortage Problem</div>', unsafe_allow_html=True)
        st.markdown('<h2 class="jn-section-title">Why communities struggle during supply gaps</h2>', unsafe_allow_html=True)
        st.markdown(
            '<p class="jn-section-sub">When shortages strike, fragmented communication leads to delayed response, '
            'duplicate requests, and poor visibility into safe available supply.</p>',
            unsafe_allow_html=True,
        )
        p1, p2, p3 = st.columns(3)
        problems = [
            (
                "📣",
                "Fragmented Complaints",
                "Citizens call multiple offices without ticket IDs, leaving no reliable way to track progress or stop duplicate complaints.",
            ),
            (
                "⚖️",
                "Unclear Prioritization",
                "Without transparent urgency rules, officers struggle to identify which areas face critical demand or have been waiting longest.",
            ),
            (
                "🧪",
                "Supply & Safety Blind Spots",
                "Using unverified sources or over-allocating beyond supply capacity wastes time and risks unsafe distribution.",
            ),
        ]
        for col, (icon, title, desc) in zip((p1, p2, p3), problems):
            with col:
                st.markdown(
                    f'<div class="jn-card"><div class="jn-icon-box">{icon}</div>'
                    f"<h4>{title}</h4><p>{desc}</p></div>",
                    unsafe_allow_html=True,
                )

        st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="jn-section-kicker">Our Solution</div>', unsafe_allow_html=True)
        sol_l, sol_r = st.columns([1.3, 1.0], gap="large")
        with sol_l:
            st.markdown('<h2 class="jn-section-title">One connected workflow for citizens, officers &amp; leadership</h2>', unsafe_allow_html=True)
            st.markdown(
                """
                JalNexus brings every shortage report, water source, and approval remark into a single
                role-based web application:

                - **Citizens** submit complaints with instant ticket IDs, duplicate checks, and private status tracking.
                - **Authority Officers** prioritize complaints, maintain verified source stocks, and submit allocation plans.
                - **Higher Authorities** monitor district-wide demand vs supply, audit officer actions, and approve or reject proposals.
                """
            )
        with sol_r:
            st.markdown(
                """
                <div class="jn-card" style="background:linear-gradient(135deg,#F0F9FF 0%,#FFFFFF 100%); border-color:#BAE6FD;">
                  <span class="jn-pill pill-role">Three Role-Based Portals</span>
                  <h4>Citizen Portal</h4>
                  <p>Secure registration, private complaint history, ticket tracker, and nearby source suggestions.</p>
                  <hr style="border:none;border-top:1px solid #E2E8F0;margin:0.8rem 0;"/>
                  <h4>Authority Officer Console</h4>
                  <p>Complaint triage, status remarks, source editing, matching proposals, and Plotly analytics.</p>
                  <hr style="border:none;border-top:1px solid #E2E8F0;margin:0.8rem 0;"/>
                  <h4>Higher Authority Dashboard</h4>
                  <p>District shortage overview, officer activity log, and proposal approval governance.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # HOW IT WORKS
    if section in ("home", "how"):
        st.markdown("<div style='height:1.4rem;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="jn-section-kicker">How JalNexus Works</div>', unsafe_allow_html=True)
        st.markdown('<h2 class="jn-section-title">From shortage report to reviewed allocation plan</h2>', unsafe_allow_html=True)
        st.markdown(
            '<p class="jn-section-sub">A transparent 4-step workflow built around planning support and full accountability.</p>',
            unsafe_allow_html=True,
        )
        steps = [
            ("1", "Citizen Reports Shortage", "Register securely and submit area, issue category, required litres, and urgency to receive a unique Ticket ID."),
            ("2", "Triage & Prioritize", "Transparent scoring weighs urgency, issue type, volume, and wait time (>24h delay flag) with duplicate checks."),
            ("3", "Match Verified Sources", "The matching engine filters quality-verified sources, sorts by entered distance, caps by capacity, and highlights shortfalls."),
            ("4", "Approve & Track Actions", "Officers submit allocation proposals; Higher Authorities approve or reject with remarks while citizens track updates."),
        ]
        scols = st.columns(4)
        for col, (num, title, desc) in zip(scols, steps):
            with col:
                st.markdown(
                    f'<div class="jn-card"><span class="jn-step-num">{num}</span>'
                    f"<h4>{title}</h4><p>{desc}</p></div>",
                    unsafe_allow_html=True,
                )

    # KEY FEATURES & ROLE BENEFITS
    if section in ("home", "features"):
        st.markdown("<div style='height:1.4rem;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="jn-section-kicker">Key Features</div>', unsafe_allow_html=True)
        st.markdown('<h2 class="jn-section-title">Built for clarity, accountability &amp; mobile access</h2>', unsafe_allow_html=True)
        feats = [
            ("🎫", "Unique Ticket Tracking", "Every complaint receives a trackable ticket (`JN-001`) visible only to its owner and authorized officers."),
            ("🛡️", "Role-Based Access Control", "Salted bcrypt password hashing with strict separation for Citizens, Authority Officers, and Higher Authorities."),
            ("⚠️", "Duplicate & Delay Alerts", "Detects repeat open complaints in the same area/issue and flags open tickets waiting over 24 hours."),
            ("💧", "Verified Source Matching", "Excludes unverified or empty sources and visualizes demand vs usable supply with shortfall guidance."),
            ("📋", "Approval & Audit Trail", "Records every status update, source edit, and admin approval/rejection with timestamps and remarks."),
            ("🌐", "English & Telugu Toggle", "Switch key dashboard labels between English and తెలుగు for wider community accessibility."),
        ]
        row1 = st.columns(3)
        row2 = st.columns(3)
        for col, (icon, title, desc) in zip(row1 + row2, feats):
            with col:
                st.markdown(
                    f'<div class="jn-card"><div class="jn-icon-box">{icon}</div>'
                    f"<h4>{title}</h4><p>{desc}</p></div>",
                    unsafe_allow_html=True,
                )

        st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)
        b1, b2 = st.columns(2, gap="large")
        with b1:
            st.markdown(
                """
                <div class="jn-card">
                  <span class="jn-pill pill-verified">For Citizens</span>
                  <h4>Faster, transparent water support requests</h4>
                  <p>• Submit mobile-friendly complaints in under a minute<br/>
                     • Know immediately if an open issue already exists nearby<br/>
                     • Track every officer remark using your Ticket ID<br/>
                     • Private profile and complaint history protected by login<br/>
                     • Preview planning suggestions from verified nearby demo sources</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with b2:
            st.markdown(
                """
                <div class="jn-card">
                  <span class="jn-pill pill-role">For Authorities &amp; Leadership</span>
                  <h4>Smarter triage, oversight &amp; data-backed decisions</h4>
                  <p>• Search, filter by area/date/status, and export CSV reports<br/>
                     • Edit water source stock, capacity, and verification flags<br/>
                     • Visualize trends, demand vs supply, and shortage hotspots<br/>
                     • Review and approve/reject allocation proposals with remarks<br/>
                     • Monitor officer actions across the district from one log</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with st.expander("Prototype Honesty: What Is Implemented vs. Production Future Scope"):
            hl, hr = st.columns(2)
            with hl:
                st.markdown("**Implemented in this Application**")
                st.markdown(
                    "- Relational SQLite database with safe migration from legacy tables\n"
                    "- Salted bcrypt password hashing & role-based access control\n"
                    "- Citizen signup, private complaint tracking & profile edits\n"
                    "- Officer triage, remarks, source CRUD & allocation proposals\n"
                    "- Higher Authority approvals, hotspot overview & activity logs\n"
                    "- Interactive Plotly analytics & CSV exports"
                )
            with hr:
                st.markdown("**Future Scope for Production Deployment**")
                st.markdown(
                    "- SMS / OTP mobile verification & email alerts\n"
                    "- GPS distance calculation & live GIS map routing\n"
                    "- Real-time IoT reservoir sensors & SCADA integration\n"
                    "- Accredited laboratory water-quality testing feeds\n"
                    "- Automated tanker fleet dispatch & live municipal APIs\n"
                    "- Cloud PostgreSQL, HTTPS reverse proxy, SSO & MFA"
                )

    # CONTACT SECTION
    if section in ("home", "contact"):
        st.markdown("<div style='height:1.4rem;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="jn-section-kicker">Contact</div>', unsafe_allow_html=True)
        st.markdown('<h2 class="jn-section-title">Get in touch with the JalNexus team</h2>', unsafe_allow_html=True)
        cl, cr = st.columns([1.2, 1.0], gap="large")
        with cl:
            with st.form("landing_contact_form", clear_on_submit=True):
                c_name = st.text_input("Your Name", placeholder="Full name")
                c_email = st.text_input("Email Address", placeholder="you@example.com")
                c_org = st.text_input("Organization / Area (optional)", placeholder="Municipality / Community / College")
                c_msg = st.text_area("Message", placeholder="Questions, feedback, or pilot inquiry...")
                send = st.form_submit_button("Send Message", type="primary")
                if send:
                    if not normalize_text(c_name) or not validate_email(c_email) or not c_msg.strip():
                        st.error("Please enter your name, a valid email address, and a message.")
                    else:
                        save_contact_message(c_name, c_email, c_org, c_msg)
                        st.success("Thank you! Your message has been saved locally in our prototype database.")
        with cr:
            st.markdown(
                """
                <div class="jn-card">
                  <h4>Ready to try the platform?</h4>
                  <p>Create a Citizen account to submit and track a water shortage complaint,
                     or sign in as an Authority Officer / Higher Authority to inspect the full workflow.</p>
                  <hr style="border:none;border-top:1px solid #E2E8F0;margin:0.85rem 0;"/>
                  <p><strong>Project Type:</strong> Smart Water Shortage Support Prototype<br/>
                     <strong>Data Notice:</strong> Demo water sources &amp; local SQLite DB<br/>
                     <strong>Support Email:</strong> support@jalnexus.local (placeholder)</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            cta1, cta2 = st.columns(2)
            with cta1:
                st.button(
                    "Citizen Sign Up",
                    type="primary",
                    key="footer_signup",
                    width="stretch",
                    on_click=navigate_to,
                    kwargs={"page": "signup", "rerun": False},
                )
            with cta2:
                st.button(
                    "Portal Login",
                    key="footer_login",
                    width="stretch",
                    on_click=navigate_to,
                    kwargs={"page": "login", "rerun": False},
                )

    # FOOTER (links use centralized navigate_to() to preserve session state)
    st.markdown(
        f"""
        <div class="jn-footer" style="border-bottom-left-radius:0; border-bottom-right-radius:0; margin-bottom:0; padding-bottom:1.1rem;">
            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:1.5rem;">
                <div style="max-width:460px;">
                    <h4>💧 {APP_NAME}</h4>
                    <p style="margin:0; color:#94A3B8;">{APP_TAGLINE}</p>
                    <p style="margin:0.65rem 0 0 0; font-size:0.8rem; color:#64748B;">
                        Prototype disclaimer: Source suggestions are planning estimates using demo data,
                        not confirmed tanker deliveries, GPS calculations, or live government records.
                    </p>
                </div>
                <div>
                    <h4>Built With</h4>
                    <p style="margin:0; color:#94A3B8;">Python • Streamlit • SQLite<br/>
                       Plotly Analytics • bcrypt Security</p>
                </div>
            </div>
            <hr style="border:none; border-top:1px solid #1E293B; margin:1.1rem 0 0.25rem 0;"/>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="jn_footer_nav"):
        f_cols = st.columns([0.85, 0.85, 1.15, 0.95, 0.9, 0.85, 0.95], gap="small")
        footer_items = [
            ("home", "Home"),
            ("about", "About"),
            ("how", "How It Works"),
            ("features", "Features"),
            ("contact", "Contact"),
            ("login", "Login"),
            ("signup", "Sign Up"),
        ]
        for col, (slug, label) in zip(f_cols, footer_items):
            with col:
                if slug in ("login", "signup"):
                    cur = get_current_user()
                    f_target = ROLE_TO_PAGE.get(cur["role"], "home") if cur else slug
                    f_tab = "overview" if cur else None
                else:
                    f_target = slug
                    f_tab = None
                st.button(
                    label,
                    key=f"footer_nav_{slug}",
                    width="stretch",
                    on_click=navigate_to,
                    kwargs={"page": f_target, "tab": f_tab, "rerun": False},
                )
    st.markdown(
        """
        <div class="jn-footer" style="border-top-left-radius:0; border-top-right-radius:0; margin-top:0; padding-top:0.4rem; padding-bottom:1.25rem;">
            <div style="font-size:0.8rem; color:#64748B;">
                © 2026 JalNexus Hackathon Prototype. All demonstration data is clearly labelled.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
