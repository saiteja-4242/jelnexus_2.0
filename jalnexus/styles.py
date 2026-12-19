"""Modern SaaS visual design system for JalNexus (blue/white water theme)."""

import streamlit as st


def inject_global_styles(public_page: bool = False) -> None:
    sidebar_hide_css = (
        """
        section[data-testid="stSidebar"] { display: none !important; }
        button[data-testid="collapsedControl"] { display: none !important; }
        div[data-testid="stSidebarCollapsedControl"] { display: none !important; }
        """
        if public_page
        else ""
    )

    container_max = "1220px" if public_page else "1360px"
    top_pad = "0.65rem" if public_page else "1.0rem"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Noto+Sans+Telugu:wght@400;600;700&display=swap');

        :root {{
            --jn-primary: #0284C7;
            --jn-primary-dark: #0369A1;
            --jn-primary-soft: #E0F2FE;
            --jn-navy: #0F172A;
            --jn-slate: #475569;
            --jn-muted: #64748B;
            --jn-border: #E2E8F0;
            --jn-bg: #F8FAFC;
            --jn-card: #FFFFFF;
            --jn-teal: #0D9488;
        }}

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', 'Noto Sans Telugu', system-ui, -apple-system, sans-serif;
            color: var(--jn-navy);
        }}

        /* Hide Streamlit default chrome */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        div[data-testid="stToolbar"] {{ display: none !important; }}
        div[data-testid="stDecoration"] {{ display: none !important; }}
        header[data-testid="stHeader"] {{
            background: transparent;
            height: 0.5rem;
        }}

        {sidebar_hide_css}

        .stApp {{
            background: var(--jn-bg);
        }}

        .block-container {{
            max-width: {container_max};
            padding-top: {top_pad};
            padding-bottom: 2.5rem;
            padding-left: 1.5rem;
            padding-right: 1.5rem;
        }}

        /* Brand Navbar (Global HTML SaaS Navigation) */
        .jn-navbar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
            background: rgba(255, 255, 255, 0.94);
            backdrop-filter: blur(8px);
            border: 1px solid var(--jn-border);
            border-radius: 16px;
            padding: 0.65rem 1rem;
            margin-bottom: 1.15rem;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
            flex-wrap: wrap;
        }}
        .jn-brand-link {{
            display: inline-flex;
            align-items: center;
            gap: 0.55rem;
            font-size: 1.28rem;
            font-weight: 800;
            color: var(--jn-navy) !important;
            text-decoration: none !important;
            letter-spacing: -0.02em;
            line-height: 1;
            padding: 0.25rem 0.2rem;
            border-radius: 10px;
            transition: opacity 0.15s ease;
        }}
        .jn-brand-link:hover {{
            opacity: 0.85;
            text-decoration: none !important;
        }}
        .jn-brand-link span.accent {{ color: var(--jn-primary); }}
        .jn-nav-links {{
            display: flex;
            align-items: center;
            gap: 0.25rem;
            flex-wrap: wrap;
        }}
        .jn-nav-link {{
            display: inline-flex;
            align-items: center;
            padding: 0.46rem 0.82rem;
            border-radius: 10px;
            font-size: 0.88rem;
            font-weight: 600;
            color: var(--jn-slate) !important;
            text-decoration: none !important;
            transition: background 0.15s ease, color 0.15s ease;
            white-space: nowrap;
        }}
        .jn-nav-link:hover {{
            background: #F1F5F9;
            color: var(--jn-navy) !important;
            text-decoration: none !important;
        }}
        .jn-nav-link.active {{
            background: #E0F2FE;
            color: #0369A1 !important;
            font-weight: 700;
        }}
        .jn-nav-actions {{
            display: flex;
            align-items: center;
            gap: 0.45rem;
            flex-wrap: wrap;
        }}
        .jn-nav-btn-outline {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            padding: 0.45rem 0.95rem;
            border-radius: 10px;
            font-size: 0.86rem;
            font-weight: 700;
            color: #0369A1 !important;
            background: #FFFFFF;
            border: 1.5px solid #BAE6FD;
            text-decoration: none !important;
            transition: all 0.15s ease;
            white-space: nowrap;
        }}
        .jn-nav-btn-outline:hover {{
            background: #F0F9FF;
            border-color: #0284C7;
            text-decoration: none !important;
        }}
        .jn-nav-btn-outline.active {{
            background: #E0F2FE;
            border-color: #0284C7;
        }}
        .jn-nav-btn-primary {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            padding: 0.48rem 1.05rem;
            border-radius: 10px;
            font-size: 0.86rem;
            font-weight: 700;
            color: #FFFFFF !important;
            background: linear-gradient(135deg, #0284C7, #0369A1);
            border: 1.5px solid transparent;
            text-decoration: none !important;
            box-shadow: 0 4px 12px rgba(2, 132, 199, 0.22);
            transition: all 0.15s ease;
            white-space: nowrap;
        }}
        .jn-nav-btn-primary:hover {{
            opacity: 0.94;
            box-shadow: 0 6px 16px rgba(2, 132, 199, 0.30);
            text-decoration: none !important;
        }}
        .jn-nav-btn-primary.active {{
            outline: 2px solid #7DD3FC;
            outline-offset: 2px;
        }}
        .jn-brand {{
            display: flex;
            align-items: center;
            gap: 0.55rem;
            font-size: 1.32rem;
            font-weight: 800;
            color: var(--jn-navy);
            letter-spacing: -0.02em;
            line-height: 1;
            padding-top: 0.45rem;
        }}
        .jn-brand span.accent {{ color: var(--jn-primary); }}
        .jn-nav-wrap {{
            border-bottom: 1px solid var(--jn-border);
            padding-bottom: 0.65rem;
            margin-bottom: 1.15rem;
        }}

        /* Hero Section */
        .jn-hero {{
            background: linear-gradient(135deg, #0C4A6E 0%, #0369A1 50%, #0284C7 100%);
            border-radius: 22px;
            padding: 2.8rem 2.6rem;
            color: #FFFFFF;
            box-shadow: 0 18px 42px rgba(2, 132, 199, 0.20);
            margin-bottom: 1.2rem;
            position: relative;
            overflow: hidden;
        }}
        .jn-eyebrow {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: rgba(255,255,255,0.16);
            border: 1px solid rgba(255,255,255,0.28);
            color: #E0F2FE;
            padding: 0.3rem 0.8rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.02em;
            margin-bottom: 1rem;
        }}
        .jn-hero-title {{
            font-size: 2.6rem;
            font-weight: 800;
            line-height: 1.13;
            letter-spacing: -0.03em;
            margin: 0 0 0.85rem 0;
            color: #FFFFFF;
        }}
        .jn-hero-tagline {{
            font-size: 1.12rem;
            font-weight: 600;
            color: #BAE6FD;
            margin: 0 0 0.65rem 0;
        }}
        .jn-hero-sub {{
            font-size: 0.98rem;
            line-height: 1.6;
            color: #E0F2FE;
            margin: 0 0 1.4rem 0;
            max-width: 560px;
        }}

        /* Section headers */
        .jn-section-kicker {{
            text-transform: uppercase;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            color: var(--jn-primary);
            margin-bottom: 0.25rem;
        }}
        .jn-section-title {{
            font-size: 1.85rem;
            font-weight: 800;
            letter-spacing: -0.025em;
            color: var(--jn-navy);
            margin: 0 0 0.35rem 0;
            line-height: 1.2;
        }}
        .jn-section-sub {{
            font-size: 0.98rem;
            color: var(--jn-slate);
            margin: 0 0 1.25rem 0;
            max-width: 680px;
        }}

        /* Cards */
        .jn-card {{
            background: #FFFFFF;
            border: 1px solid var(--jn-border);
            border-radius: 16px;
            padding: 1.35rem 1.4rem;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
            height: 100%;
            margin-bottom: 0.9rem;
        }}
        .jn-card h4 {{
            font-size: 1.04rem;
            font-weight: 700;
            color: var(--jn-navy);
            margin: 0.5rem 0 0.35rem 0;
        }}
        .jn-card p {{
            font-size: 0.9rem;
            color: var(--jn-slate);
            line-height: 1.55;
            margin: 0;
        }}
        .jn-icon-box {{
            width: 42px;
            height: 42px;
            border-radius: 11px;
            background: #E0F2FE;
            color: #0284C7;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 1.25rem;
            font-weight: 700;
        }}
        .jn-step-num {{
            width: 34px;
            height: 34px;
            border-radius: 999px;
            background: linear-gradient(135deg, #0284C7, #0EA5E9);
            color: #FFFFFF;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.9rem;
            font-weight: 800;
        }}

        /* KPI Metric Card */
        div[data-testid="stMetric"] {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 0.95rem 1.1rem;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04);
        }}
        div[data-testid="stMetric"] label {{
            color: #64748B !important;
            font-size: 0.82rem !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stMetricValue"] {{
            color: #0F172A !important;
            font-weight: 800 !important;
        }}

        /* Dashboard Top Bar */
        .jn-dash-header {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 1rem 1.3rem;
            margin-bottom: 1.1rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.7rem;
            box-shadow: 0 3px 12px rgba(15, 23, 42, 0.03);
        }}
        .jn-dash-title {{
            font-size: 1.45rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0;
            line-height: 1.2;
        }}
        .jn-dash-sub {{
            font-size: 0.86rem;
            color: #64748B;
            margin: 0.15rem 0 0 0;
        }}

        /* Semantic Pills / Badges */
        .jn-pill {{
            display: inline-block;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 0.01em;
        }}
        .pill-pending {{ background: #FEF3C7; color: #B45309; }}
        .pill-progress {{ background: #DBEAFE; color: #1D4ED8; }}
        .pill-resolved {{ background: #DCFCE7; color: #15803D; }}
        .pill-delayed {{ background: #FEE2E2; color: #B91C1C; }}
        .pill-role {{ background: #E0F2FE; color: #0369A1; }}
        .pill-demo {{ background: #F1F5F9; color: #475569; border: 1px solid #CBD5E1; }}
        .pill-verified {{ background: #CCFBF1; color: #0F766E; }}

        /* Sidebar Profile Card */
        section[data-testid="stSidebar"] {{
            background: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }}
        .jn-user-box {{
            background: linear-gradient(135deg, #F0F9FF 0%, #E0F2FE 100%);
            border: 1px solid #BAE6FD;
            border-radius: 14px;
            padding: 0.85rem 0.95rem;
            margin-bottom: 0.8rem;
        }}
        .jn-avatar {{
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: #0284C7;
            color: #FFFFFF;
            font-weight: 800;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.95rem;
            margin-right: 0.55rem;
        }}

        /* Buttons */
        div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button {{
            border-radius: 10px;
            font-weight: 600;
            min-height: 42px;
            transition: all 0.15s ease;
        }}
        div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] {{
            background: linear-gradient(135deg, #0284C7, #0369A1);
            border: none;
            color: #FFFFFF;
        }}
        div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button[kind="primary"]:hover {{
            box-shadow: 0 6px 16px rgba(2, 132, 199, 0.28);
            transform: translateY(-1px);
        }}

        /* Auth Container */
        .jn-auth-card {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 18px;
            padding: 1.6rem 1.8rem;
            box-shadow: 0 12px 30px rgba(15, 23, 42, 0.06);
            margin-bottom: 1rem;
        }}

        /* Empty State */
        .jn-empty {{
            background: #FFFFFF;
            border: 1px dashed #CBD5E1;
            border-radius: 14px;
            padding: 1.8rem 1.2rem;
            text-align: center;
            color: #64748B;
            margin: 0.6rem 0;
        }}
        .jn-empty strong {{
            display: block;
            color: #0F172A;
            font-size: 1rem;
            margin-bottom: 0.25rem;
        }}

        /* Footer */
        .jn-footer {{
            background: #0F172A;
            color: #CBD5E1;
            border-radius: 18px;
            padding: 2rem 2.2rem;
            margin-top: 2rem;
            font-size: 0.88rem;
            line-height: 1.65;
        }}
        .jn-footer h4 {{
            color: #FFFFFF;
            font-size: 1rem;
            margin: 0 0 0.5rem 0;
        }}

        /* Mobile / Tablet responsiveness */
        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 0.75rem;
                padding-right: 0.75rem;
                padding-top: 0.5rem;
            }}
            .jn-hero {{
                padding: 1.55rem 1.25rem;
                border-radius: 16px;
            }}
            .jn-hero-title {{
                font-size: 1.7rem;
            }}
            .jn-hero-tagline {{
                font-size: 0.96rem;
            }}
            .jn-section-title {{
                font-size: 1.45rem;
            }}
            .jn-footer {{
                padding: 1.35rem 1.2rem;
            }}
            .jn-navbar {{
                padding: 0.65rem 0.75rem;
                gap: 0.55rem;
            }}
            .jn-nav-links, .jn-nav-actions {{
                width: 100%;
                justify-content: flex-start;
            }}
            .jn-nav-link {{
                padding: 0.38rem 0.6rem;
                font-size: 0.82rem;
            }}
            .jn-nav-btn-outline, .jn-nav-btn-primary {{
                flex: 1 1 auto;
                padding: 0.42rem 0.7rem;
                font-size: 0.82rem;
            }}
            div.stButton > button, div.stFormSubmitButton > button {{
                width: 100%;
            }}
        }}
        /* Scoped styling for native-router navbar, sidebar brand, and footer buttons */
        .st-key-jn_navbar_bar {{
            background: rgba(255, 255, 255, 0.94);
            backdrop-filter: blur(8px);
            border: 1px solid var(--jn-border);
            border-radius: 16px;
            padding: 0.45rem 0.9rem;
            margin-bottom: 1.15rem;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
        }}
        .st-key-jn_navbar_bar [data-testid="stVerticalBlock"] {{
            gap: 0.25rem;
        }}
        .st-key-jn_nav_brand div.stButton > button,
        .st-key-jn_sb_brand div.stButton > button {{
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: var(--jn-navy) !important;
            font-size: 1.24rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.02em !important;
            padding: 0.1rem 0.2rem !important;
            min-height: 36px !important;
            justify-content: flex-start !important;
            text-align: left !important;
        }}
        .st-key-jn_nav_brand div.stButton > button:hover,
        .st-key-jn_sb_brand div.stButton > button:hover {{
            opacity: 0.8 !important;
            background: transparent !important;
            transform: none !important;
            box-shadow: none !important;
        }}
        .st-key-jn_sb_brand {{
            padding-bottom: 0.45rem;
        }}
        .st-key-jn_nav_links div.stButton > button {{
            min-height: 38px !important;
            padding: 0.35rem 0.55rem !important;
            border-radius: 10px !important;
            font-size: 0.86rem !important;
            font-weight: 600 !important;
            border: none !important;
            box-shadow: none !important;
            white-space: nowrap !important;
        }}
        .st-key-jn_nav_links div.stButton > button[kind="secondary"] {{
            background: transparent !important;
            color: var(--jn-slate) !important;
        }}
        .st-key-jn_nav_links div.stButton > button[kind="secondary"]:hover {{
            background: #F1F5F9 !important;
            color: var(--jn-navy) !important;
        }}
        .st-key-jn_nav_links div.stButton > button[kind="primary"] {{
            background: #E0F2FE !important;
            color: #0369A1 !important;
            font-weight: 700 !important;
            transform: none !important;
            box-shadow: none !important;
        }}
        .st-key-jn_nav_actions div.stButton > button {{
            min-height: 38px !important;
            padding: 0.35rem 0.65rem !important;
            border-radius: 10px !important;
            font-size: 0.85rem !important;
            font-weight: 700 !important;
            white-space: nowrap !important;
        }}
        .st-key-jn_nav_actions div.stButton > button[kind="secondary"] {{
            background: #FFFFFF !important;
            color: #0369A1 !important;
            border: 1.5px solid #BAE6FD !important;
        }}
        .st-key-jn_nav_actions div.stButton > button[kind="secondary"]:hover {{
            background: #F0F9FF !important;
            border-color: #0284C7 !important;
        }}
        .st-key-jn_footer_nav {{
            background: #0F172A;
            padding: 0.1rem 2.2rem 0.2rem 2.2rem;
            margin-top: -1px;
        }}
        .st-key-jn_footer_nav div.stButton > button {{
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: #CBD5E1 !important;
            min-height: 32px !important;
            padding: 0.15rem 0.35rem !important;
            font-size: 0.84rem !important;
            font-weight: 600 !important;
            justify-content: flex-start !important;
        }}
        .st-key-jn_footer_nav div.stButton > button:hover {{
            color: #7DD3FC !important;
            background: rgba(255, 255, 255, 0.06) !important;
            transform: none !important;
        }}

        @media (max-width: 768px) {{
            .st-key-jn_footer_nav {{
                padding: 0.25rem 1.2rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def brand_logo_html(size: int = 28) -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 36 36" fill="none" '
        f'xmlns="http://www.w3.org/2000/svg">'
        f'<rect width="36" height="36" rx="10" fill="url(#jnGrad)"/>'
        f'<path d="M18 7C18 7 10 15.8 10 21.4C10 25.8 13.6 29.2 18 29.2C22.4 29.2 '
        f'26 25.8 26 21.4C26 15.8 18 7 18 7Z" fill="white" fill-opacity="0.95"/>'
        f'<circle cx="15" cy="21" r="2.1" fill="#0284C7"/>'
        f'<circle cx="21" cy="21" r="2.1" fill="#0EA5E9"/>'
        f'<path d="M15 21L21 21" stroke="#0369A1" stroke-width="1.6" stroke-linecap="round"/>'
        f'<defs><linearGradient id="jnGrad" x1="0" y1="0" x2="36" y2="36" gradientUnits="userSpaceOnUse">'
        f'<stop stop-color="#0369A1"/><stop offset="1" stop-color="#0EA5E9"/>'
        f'</linearGradient></defs></svg>'
    )


def status_pill(status: str) -> str:
    cls = {
        "Pending": "pill-pending",
        "In Progress": "pill-progress",
        "Resolved": "pill-resolved",
        "Verified": "pill-verified",
        "Pending Approval": "pill-pending",
        "Approved": "pill-resolved",
        "Rejected": "pill-delayed",
    }.get(status, "pill-demo")
    return f'<span class="jn-pill {cls}">{status}</span>'


def dashboard_header(title: str, subtitle: str, role_label: str) -> None:
    st.markdown(
        f"""
        <div class="jn-dash-header">
            <div>
                <h1 class="jn-dash-title">{title}</h1>
                <p class="jn-dash-sub">{subtitle}</p>
            </div>
            <div style="display:flex; gap:0.45rem; flex-wrap:wrap;">
                <span class="jn-pill pill-role">{role_label}</span>
                <span class="jn-pill pill-demo">Prototype • Demo Sources</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def empty_state(title: str, message: str) -> None:
    st.markdown(
        f"""
        <div class="jn-empty">
            <strong>{title}</strong>
            <span>{message}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
