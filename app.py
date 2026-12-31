import streamlit as st
import pandas as pd
import os
import time
import hashlib
import html

from dotenv import load_dotenv

from src.google_sheets import get_client, list_spreadsheets_tabs
from src.automation import run_langchain_agent

from src.user_management import (
    ensure_initial_admin,
    authenticate_user,
    create_user,
    list_users,
    update_user_status,
    reset_user_password,
    delete_user
)

load_dotenv()

# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Merrito | Lead Status Agent",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================================================
# SESSION STATE
# ==================================================

defaults = {
    "auth_user": None,
    "result": None,
    "processed_file_hash": None,
    "processing_time": None,
    "tabs": [],
    "ui_theme": "Dark",
    "page": "Lead Automation",
    "sheet_id": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==================================================
# THEME CONFIGURATION
# ==================================================

def apply_theme():

    if st.session_state.ui_theme == "Dark":
        bg, fg, muted = "#0a0a0a", "#f5f5f5", "#a3a3a3"
        surface, surface2, border = "#141414", "#222222", "#2e2e2e"
        sidebar, hover, scheme = "#000000", "#1a1a1a", "dark"

    else:
        bg, fg, muted = "#f7f7f8", "#111111", "#4b4b52"
        surface, surface2, border = "#ffffff", "#efeaff", "#c9c9d1"
        sidebar, hover, scheme = "#ffffff", "#f1f1f4", "light"

    input_bg = table_bg = surface

    css = f"""
    <style>

    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    :root {{
        --bg: {bg};
        --fg: {fg};
        --muted: {muted};
        --surface: {surface};
        --surface2: {surface2};
        --border: {border};
        --input-bg: {input_bg};
        --table-bg: {table_bg};

        --brand: #7833fe;
        --brand-dark: #652bd6;
        --brand-soft: #c7aaff;
        --yellow: #ffd21f;
    }}

    /* GLOBAL PAGE */

    html, body {{
        background-color: var(--bg) !important;
        color: var(--fg) !important;
        font-family: 'Inter', sans-serif !important;
    }}

    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"] {{
        background-color: var(--bg) !important;
        color: var(--fg) !important;
    }}

    /* Top padding keeps the header clear of Streamlit's top bar */
    [data-testid="stMainBlockContainer"] {{
        padding: 4.5rem 2.5rem 2rem 2.5rem !important;
        max-width: 1600px !important;
    }}

    [data-testid="stHeader"] {{
        background: transparent !important;
    }}

    [data-testid="stToolbar"] {{
        right: 1rem;
    }}

    /* SIDEBAR */

    [data-testid="stSidebar"] {{
        background-color: var(--surface) !important;
        border-right: 1px solid var(--border);
    }}

    [data-testid="stSidebar"] > div:first-child {{
        background-color: var(--surface) !important;
    }}

    [data-testid="stSidebar"] * {{
        font-family: 'Inter', sans-serif !important;
    }}

    /* Keep icons as icons (fixes the "keyboard_do..." text) */
    [data-testid="stIconMaterial"],
    [data-testid="stSidebar"] [data-testid="stIconMaterial"] {{
        font-family: 'Material Symbols Rounded' !important;
    }}

    /* GENERAL TEXT */

    .stApp,
    .stMarkdown,
    .stMarkdown p,
    .stMarkdown li,
    .stText,
    .stCaption,
    label,
    [data-testid="stWidgetLabel"],
    [data-testid="stMarkdownContainer"] {{
        color: var(--fg);
        font-family: 'Inter', sans-serif !important;
    }}

    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p,
    .stCaption {{
        color: var(--muted) !important;
    }}

    h1, h2, h3, h4, h5, h6 {{
        color: var(--fg) !important;
        font-family: 'Inter', sans-serif !important;
        font-weight: 700 !important;
        letter-spacing: -0.4px;
    }}

    /* HEADER */

    .brand-header {{
        display: flex;
        align-items: center;
        gap: 12px;
        min-height: 48px;
    }}

    .brand-icon {{
        width: 46px;
        height: 46px;
        min-width: 46px;
        border-radius: 13px;
        display: flex;
        justify-content: center;
        align-items: center;
        background: linear-gradient(135deg, #7833fe, #9b68ff);
        color: #ffffff !important;
        font-size: 23px;
        box-shadow: 0 5px 18px rgba(120,51,254,0.35);
    }}

    .brand-name {{
        color: var(--fg) !important;
        font-size: 19px;
        font-weight: 800;
        letter-spacing: 1px;
        line-height: 1.3;
    }}

    .brand-subtitle {{
        color: var(--muted) !important;
        font-size: 10px;
        letter-spacing: 1.5px;
        margin-top: 3px;
    }}

    /* HERO SECTION */

    .page-hero {{
        width: 100%;
        box-sizing: border-box;
        padding: 26px 30px;
        margin-bottom: 22px;
        border-radius: 18px;
        border: 1px solid var(--border);
        background: linear-gradient(120deg, rgba(120,51,254,0.20), var(--surface) 65%);
    }}

    .page-eyebrow {{
        color: #a17aff !important;
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        margin-bottom: 9px;
    }}

    .page-title {{
        color: var(--fg) !important;
        font-size: clamp(25px, 3vw, 35px);
        font-weight: 800;
        line-height: 1.25;
        letter-spacing: -1px;
        overflow-wrap: anywhere;
    }}

    .page-description {{
        color: var(--muted) !important;
        font-size: 14px;
        margin-top: 9px;
        line-height: 1.7;
        max-width: 850px;
    }}

    /* METRIC CARDS */

    .metric-card {{
        background: var(--surface);
        border: 1px solid var(--border);
        border-top: 3px solid #7833fe;
        border-radius: 14px;
        padding: 18px;
        min-height: 115px;
        height: 100%;
        box-sizing: border-box;
        box-shadow: 0 6px 20px rgba(0,0,0,0.12);
        transition: border-color 0.2s ease, transform 0.2s ease;
        overflow-wrap: anywhere;
    }}

    .metric-card:hover {{
        border-color: #7833fe;
        transform: translateY(-2px);
    }}

    .metric-label {{
        color: var(--muted) !important;
        font-size: 12px;
        font-weight: 600;
        line-height: 1.5;
    }}

    .metric-value {{
        color: var(--fg) !important;
        font-size: 28px;
        font-weight: 800;
        margin-top: 10px;
        line-height: 1.25;
    }}

    /* SECTION HEADINGS */

    .section-heading {{
        font-size: 17px;
        font-weight: 700;
        color: var(--fg) !important;
        margin-bottom: 6px;
        line-height: 1.4;
    }}

    .section-description {{
        color: var(--muted) !important;
        font-size: 13px;
        margin-bottom: 14px;
        line-height: 1.6;
    }}

    /* CONTAINERS */

    [data-testid="stVerticalBlockBorderWrapper"] {{
        background: var(--surface) !important;
        border-color: var(--border) !important;
        border-radius: 14px !important;
    }}

    /* BUTTONS */

    .stButton > button,
    .stFormSubmitButton > button,
    .stDownloadButton > button {{
        background: #7833fe !important;
        color: #ffffff !important;
        border: 1px solid #7833fe !important;
        border-radius: 10px !important;
        min-height: 42px;
        font-family: 'Inter', sans-serif !important;
        font-weight: 600 !important;
        white-space: normal !important;
        width: 100%;
        box-shadow: 0 4px 14px rgba(120,51,254,0.25);
        transition: background 0.2s ease, transform 0.2s ease;
    }}

    .stButton > button:hover,
    .stFormSubmitButton > button:hover,
    .stDownloadButton > button:hover {{
        background: #652bd6 !important;
        border-color: #652bd6 !important;
        color: #ffffff !important;
        transform: translateY(-1px);
    }}

    .stButton > button:disabled,
    .stDownloadButton > button:disabled {{
        opacity: 0.5;
        box-shadow: none;
    }}

    /* INPUT FIELDS */

    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stNumberInput"] input {{
        background: var(--input-bg) !important;
        color: var(--fg) !important;
        border: 1px solid var(--border) !important;
        border-radius: 9px !important;
        min-height: 42px;
        font-family: 'Inter', sans-serif !important;
    }}

    [data-testid="stTextInput"] input::placeholder,
    [data-testid="stTextArea"] textarea::placeholder {{
        color: var(--muted) !important;
        opacity: 0.8;
    }}

    [data-testid="stSelectbox"] div[data-baseweb="select"],
    [data-testid="stMultiSelect"] div[data-baseweb="select"] {{
        background: var(--input-bg) !important;
        color: var(--fg) !important;
        border-radius: 9px !important;
    }}

    [data-testid="stSelectbox"] div,
    [data-testid="stMultiSelect"] div {{
        color: var(--fg);
    }}

    [data-baseweb="popover"],
    [data-baseweb="menu"],
    [role="listbox"] {{
        background: var(--surface) !important;
        color: var(--fg) !important;
    }}

    [role="option"] {{
        color: var(--fg) !important;
    }}

    /* RADIO AND CHECKBOX */

    [data-testid="stRadio"] label,
    [data-testid="stCheckbox"] label {{
        color: var(--fg) !important;
    }}

    [data-testid="stRadio"] p,
    [data-testid="stCheckbox"] p {{
        color: var(--fg) !important;
    }}

    /* FILE UPLOADER */

    [data-testid="stFileUploader"] {{
        background: var(--surface) !important;
        border: 1px dashed #7833fe !important;
        border-radius: 12px !important;
        padding: 12px !important;
    }}

    [data-testid="stFileUploader"] section {{
        background: var(--surface) !important;
    }}

    [data-testid="stFileUploader"] small,
    [data-testid="stFileUploader"] span {{
        color: var(--muted) !important;
    }}

    [data-testid="stFileUploaderDropzone"] button {{
        background: #7833fe !important;
        border-color: #7833fe !important;
    }}

    [data-testid="stFileUploaderDropzone"] button,
    [data-testid="stFileUploaderDropzone"] button * {{
        color: #ffffff !important;
    }}

    /* DATAFRAMES */

    [data-testid="stDataFrame"],
    [data-testid="stTable"] {{
        border: 1px solid var(--border);
        border-radius: 10px;
        overflow: hidden;
        width: 100%;
    }}

    /* METRICS */

    [data-testid="stMetric"] {{
        background: var(--surface) !important;
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 14px;
        min-width: 0;
    }}

    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] p {{
        color: var(--muted) !important;
    }}

    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] div {{
        color: #a17aff !important;
        overflow-wrap: anywhere;
    }}

    /* ALERTS */

    [data-testid="stAlert"] {{
        border-radius: 10px !important;
    }}

    [data-testid="stAlert"] p {{
        font-family: 'Inter', sans-serif !important;
        line-height: 1.5;
    }}

    /* EXPANDERS */

    [data-testid="stExpander"] {{
        background: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        overflow: hidden;
    }}

    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary p {{
        color: var(--fg) !important;
    }}

    /* PROGRESS */

    [data-testid="stProgressBar"] > div > div {{
        background: #7833fe !important;
    }}

    /* DIVIDERS */

    hr {{
        border-color: var(--border) !important;
    }}

    /* LOGIN NOTE */

    .login-note {{
        color: var(--muted) !important;
        font-size: 12px;
        line-height: 1.7;
        margin-top: 12px;
    }}

    /* FOOTER - NORMAL DOCUMENT FLOW, NOT FIXED */

    .custom-footer {{
        width: 100%;
        box-sizing: border-box;
        display: flex;
        justify-content: flex-end;
        align-items: center;
        margin-top: 35px;
        padding: 15px 0 5px 0;
        border-top: 1px solid var(--border);
        color: var(--muted) !important;
        font-size: 11px;
    }}

    .custom-footer strong {{
        color: #a17aff !important;
    }}

    /* RESPONSIVE LAYOUT */

    @media (max-width: 900px) {{
        [data-testid="stMainBlockContainer"] {{
            padding: 4.5rem 1.2rem 2rem 1.2rem !important;
        }}
    }}

    @media (max-width: 600px) {{
        [data-testid="stMainBlockContainer"] {{
            padding: 4rem 0.8rem 1.5rem 0.8rem !important;
        }}

        .page-hero {{
            padding: 18px;
        }}

        .page-title {{
            font-size: 25px;
        }}

        .page-description {{
            font-size: 13px;
        }}

        .metric-card {{
            padding: 13px;
            min-height: 100px;
        }}

        .metric-value {{
            font-size: 23px;
        }}

        .custom-footer {{
            justify-content: center;
            text-align: center;
        }}
    }}

    @media (prefers-reduced-motion: reduce) {{
        *, *::before, *::after {{
            animation-duration: 0.01ms !important;
            transition-duration: 0.01ms !important;
        }}
    }}

    /* ---------- SIDEBAR ---------- */
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child {{
        background-color: {sidebar} !important;
    }}

    .side-label {{
        color: var(--muted);
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1.2px;
        text-transform: uppercase;
        padding: 14px 0 4px 0;
    }}

    [data-testid="stSidebar"] .stButton > button {{
        background: transparent !important;
        border: 1px solid var(--border) !important;
        color: var(--fg) !important;
        box-shadow: none;
        min-height: 38px;
    }}

    [data-testid="stSidebar"] .stButton > button:hover {{
        background: {hover} !important;
        border-color: var(--border) !important;
        color: var(--fg) !important;
        transform: none;
    }}

    [data-testid="stSidebar"] [class*="st-key-nav_"] button {{
        border-color: transparent !important;
        justify-content: flex-start !important;
        padding-left: 12px;
    }}

    [data-testid="stSidebar"] [class*="st-key-nav_"] button > div {{
        justify-content: flex-start !important;
        width: 100%;
    }}

    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"],
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"]:hover {{
        background: var(--surface2) !important;
        border-color: transparent !important;
    }}

    [data-testid="stSidebar"] [class*="st-key-theme_"] button[kind="primary"],
    [data-testid="stSidebar"] [class*="st-key-theme_"] button[kind="primary"]:hover {{
        background: var(--surface2) !important;
        border-color: #7833fe !important;
    }}

    .user-card {{
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 2px 0 6px 0;
    }}

    .user-avatar {{
        width: 36px;
        height: 36px;
        min-width: 36px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        background: linear-gradient(135deg, #7833fe, #9b68ff);
        color: #ffffff;
        font-weight: 700;
    }}

    .user-name {{
        color: var(--fg);
        font-size: 13px;
        font-weight: 600;
        overflow-wrap: anywhere;
    }}

    .user-role {{
        color: var(--muted);
        font-size: 11px;
    }}

    /* ---------- SIDEBAR LAYOUT: one left edge, even spacing ---------- */
    [data-testid="stSidebarUserContent"] {{
        display: flex;
        flex-direction: column;
        flex: 1;
        min-height: calc(100vh - 4rem);
        padding: 0 1rem 1rem 1rem !important;
    }}

    [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {{
        gap: 0.5rem;
    }}

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{
        margin-bottom: 0;
    }}

    /* push the account block to the bottom */
    [data-testid="stSidebarUserContent"] div:has(.st-key-side_footer) {{
        display: flex;
        flex-direction: column;
        flex: 1 0 auto;
    }}

    [data-testid="stSidebarUserContent"] .st-key-side_footer {{
        margin-top: auto;
        flex: 0 0 auto;
        padding-top: 12px;
        border-top: 1px solid var(--border);
    }}

    /* ---------- LOGIN PAGE THEME BUTTONS ---------- */
    :root {{ color-scheme: {scheme}; }}

    /* ---------- USERNAME ON ONE LINE ---------- */
    .user-card > div:last-child {{ min-width: 0; flex: 1; }}
    .user-avatar {{ width: 32px; height: 32px; min-width: 32px; font-size: 13px; }}
    .user-name {{
        font-size: 11.5px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        overflow-wrap: normal;
    }}
    .user-role {{ font-size: 10px; }}

    /* ---------- BUTTON TEXT FOLLOWS THE BUTTON COLOUR ---------- */
    .stButton button *,
    .stDownloadButton button *,
    .stFormSubmitButton button * {{
        color: inherit !important;
    }}

    [data-testid="stPopover"] button {{
        background: var(--surface) !important;
        color: var(--fg) !important;
        border: 1px solid var(--border) !important;
    }}

    [data-testid="stPopover"] button * {{ color: inherit !important; }}

    /* ---------- INPUTS (readable in both themes) ---------- */
    [data-testid="stTextInputRootElement"],
    [data-testid="stTextInput"] [data-baseweb="input"],
    [data-testid="stTextInput"] [data-baseweb="base-input"] {{
        background: var(--input-bg) !important;
        border-color: var(--border) !important;
    }}

    [data-testid="stTextInput"] input {{
        -webkit-text-fill-color: var(--fg) !important;
        caret-color: var(--fg);
    }}

    [data-testid="stTextInput"] input::placeholder {{
        -webkit-text-fill-color: var(--muted) !important;
    }}

    [data-testid="stTextInput"] button,
    [data-testid="stTextInput"] button * {{
        background: transparent !important;
        color: var(--muted) !important;
    }}

    [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
        background: var(--input-bg) !important;
        border-color: var(--border) !important;
    }}

    [data-testid="stSelectbox"] svg {{ fill: var(--fg); }}

    [data-testid="stForm"] {{ border-color: var(--border) !important; }}

    /* ---------- SIGN OUT ---------- */
    [data-testid="stSidebar"] .st-key-signout_button button,
    [data-testid="stSidebar"] .st-key-signout_button button:hover {{
        background: linear-gradient(135deg, #7833fe, #652bd6) !important;
        border: 1px solid #7833fe !important;
        color: #ffffff !important;
        font-weight: 700 !important;
        box-shadow: 0 4px 14px rgba(120,51,254,0.35);
    }}

    [data-testid="stSidebar"] .st-key-signout_button button:hover {{
        border-color: #ffd21f !important;
        transform: translateY(-1px);
    }}

    /* ---------- BROWSER AUTOFILL (saved ID / password) ---------- */
    [data-testid="stTextInput"] input:-webkit-autofill,
    [data-testid="stTextInput"] input:-webkit-autofill:hover,
    [data-testid="stTextInput"] input:-webkit-autofill:focus,
    [data-testid="stTextInput"] input:-webkit-autofill:active {{
        -webkit-box-shadow: 0 0 0 1000px var(--input-bg) inset !important;
        box-shadow: 0 0 0 1000px var(--input-bg) inset !important;
        -webkit-text-fill-color: var(--fg) !important;
        caret-color: var(--fg) !important;
        transition: background-color 9999s ease-out 0s;
    }}

    </style>
    """

    st.markdown(css, unsafe_allow_html=True)


# ==================================================
# HEADER AND THEME SWITCH
# ==================================================

def set_theme(name):
    st.session_state.ui_theme = name


def theme_switch():

    light_col, dark_col = st.columns(2)

    for col, name, icon in [
        (light_col, "Light", ":material/light_mode:"),
        (dark_col, "Dark", ":material/dark_mode:")
    ]:
        with col:
            st.button(
                name,
                icon=icon,
                key=f"theme_{name.lower()}",
                type=(
                    "primary"
                    if st.session_state.ui_theme == name
                    else "secondary"
                ),
                use_container_width=True,
                on_click=set_theme,
                args=(name,)
            )


def set_page(name):
    st.session_state.page = name


def render_header():

    left, right = st.columns([5, 2])

    with left:
        st.markdown(
            """
            <div class="brand-header">
                <div class="brand-icon">✦</div>
                <div>
                    <div class="brand-name">MERRITO</div>
                    <div class="brand-subtitle">LEAD STATUS AGENT</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

    # Signed-in users get the theme switch in the sidebar
    if st.session_state.auth_user is None:
        with right:
            theme_switch()

    st.divider()


def render_hero(eyebrow, title, description):

    st.markdown(
        f"""
        <div class="page-hero">
            <div class="page-eyebrow">{eyebrow}</div>
            <div class="page-title">{title}</div>
            <div class="page-description">{description}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


def render_footer():

    st.markdown(
        """
        <div class="custom-footer">
            Built by <strong>&nbsp;Shikher Nigam&nbsp;</strong>
            | &nbsp;ConsoleFlare
        </div>
        """,
        unsafe_allow_html=True
    )


# ==================================================
# APPLY THEME
# ==================================================

apply_theme()
render_header()


# ==================================================
# INITIAL ADMIN
# ==================================================

try:
    ensure_initial_admin()

except Exception as e:
    st.error(f"Application setup error: {e}")
    render_footer()
    st.stop()


# ==================================================
# LOGIN PAGE
# ==================================================

def login_page():

    render_hero(
        "WELCOME BACK",
        "Sign in to your workspace.",
        "Access your lead automation workspace using your assigned credentials."
    )

    left, center, right = st.columns([1, 1.2, 1])

    with center:

        # Use a real Streamlit container instead of opening
        # an HTML div across multiple Streamlit elements.
        with st.container(border=True):

            st.markdown(
                '<div class="section-heading">Account Login</div>',
                unsafe_allow_html=True
            )

            st.markdown(
                '<div class="section-description">'
                'Enter your User ID and password to continue.'
                '</div>',
                unsafe_allow_html=True
            )

            with st.form("login_form"):

                user_id = st.text_input(
                    "User ID",
                    placeholder="Enter your User ID"
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password"
                )

                submitted = st.form_submit_button(
                    "Sign in to workspace",
                    type="primary",
                    use_container_width=True
                )

            st.markdown(
                '<div class="login-note">'
                'Your account is managed by your application administrator.'
                '</div>',
                unsafe_allow_html=True
            )

    if submitted:

        if not user_id or not password:
            st.error("Please enter both User ID and Password.")

        else:
            try:
                user = authenticate_user(user_id, password)

                if user:
                    st.session_state.auth_user = user
                    st.rerun()

                else:
                    st.error(
                        "Invalid User ID or Password, "
                        "or your account is inactive."
                    )

            except Exception as e:
                st.error(f"Login failed: {e}")


# ==================================================
# ADMIN PANEL
# ==================================================

def admin_panel():

    render_hero(
        "ADMINISTRATION",
        "User Management",
        "Create accounts, manage permissions and maintain workspace access."
    )

    try:
        users = list_users()

    except Exception as e:
        st.error(f"Could not load users: {e}")
        return

    total_users = len(users)
    active_users = sum(1 for u in users if u["is_active"])
    inactive_users = total_users - active_users
    admin_users = sum(1 for u in users if u["role"] == "admin")

    metrics = [
        ("TOTAL USERS", total_users),
        ("ACTIVE ACCOUNTS", active_users),
        ("INACTIVE ACCOUNTS", inactive_users),
        ("ADMIN ACCOUNTS", admin_users)
    ]

    metric_cols = st.columns(4)

    for col, metric in zip(metric_cols, metrics):
        with col:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-label">{metric[0]}</div>
                    <div class="metric-value">{metric[1]}</div>
                    <div class="metric-label">Workspace overview</div>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.write("")

    create_col, manage_col = st.columns([1, 1.35])

    # CREATE USER

    with create_col:

        with st.container(border=True):

            st.markdown(
                """
                <div class="section-heading">Create New User</div>
                <div class="section-description">
                    Add a new team member to the workspace.
                </div>
                """,
                unsafe_allow_html=True
            )

            with st.form("create_user_form"):

                new_user_id = st.text_input(
                    "User ID",
                    placeholder="Example: student01"
                )

                new_password = st.text_input(
                    "Initial Password",
                    type="password",
                    placeholder="Set a secure password"
                )

                role = st.selectbox(
                    "Account Role",
                    ["user", "admin"]
                )

                create_submitted = st.form_submit_button(
                    "Create Account",
                    type="primary",
                    use_container_width=True
                )

            if create_submitted:

                try:
                    create_user(
                        new_user_id,
                        new_password,
                        role
                    )

                    st.success(
                        f"Account '{new_user_id.strip()}' created successfully."
                    )
                    st.rerun()

                except Exception as e:
                    st.error(str(e))

    # EXISTING USERS

    with manage_col:

        with st.container(border=True):

            st.markdown(
                """
                <div class="section-heading">Existing Accounts</div>
                <div class="section-description">
                    Review account roles and access status.
                </div>
                """,
                unsafe_allow_html=True
            )

            if users:

                user_df = pd.DataFrame(users)

                visible_columns = [
                    c for c in [
                        "user_id",
                        "role",
                        "is_active",
                        "created_at"
                    ]
                    if c in user_df.columns
                ]

                display_df = user_df[visible_columns].copy()

                if "is_active" in display_df.columns:
                    display_df["is_active"] = (
                        display_df["is_active"]
                        .map({True: "Active", False: "Inactive"})
                    )

                display_df = display_df.rename(
                    columns={
                        "user_id": "User ID",
                        "role": "Role",
                        "is_active": "Status",
                        "created_at": "Created At"
                    }
                )

                st.dataframe(
                    display_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:
                st.info("No user accounts found.")

    # ACCOUNT ACTIONS

    if users:

        st.write("")
        st.divider()

        st.markdown(
            """
            <div class="section-heading">Account Actions</div>
            <div class="section-description">
                Select an account to change its access or credentials.
            </div>
            """,
            unsafe_allow_html=True
        )

        user_ids = [u["user_id"] for u in users]

        selected_user = st.selectbox(
            "Select account",
            user_ids
        )

        selected_record = next(
            u for u in users
            if u["user_id"] == selected_user
        )

        info1, info2, info3 = st.columns(3)

        info1.metric("Selected User", selected_record["user_id"])
        info2.metric("Role", selected_record["role"].capitalize())
        info3.metric(
            "Status",
            "Active" if selected_record["is_active"] else "Inactive"
        )

        current_admin = st.session_state.auth_user["user_id"]

        action1, action2, action3 = st.columns(3)

        with action1:

            if selected_record["is_active"]:

                if st.button("Deactivate Account", use_container_width=True):

                    try:
                        update_user_status(
                            selected_user,
                            False,
                            current_admin
                        )
                        st.success("Account deactivated.")
                        st.rerun()

                    except Exception as e:
                        st.error(str(e))

            else:

                if st.button("Activate Account", use_container_width=True):

                    try:
                        update_user_status(
                            selected_user,
                            True,
                            current_admin
                        )
                        st.success("Account activated.")
                        st.rerun()

                    except Exception as e:
                        st.error(str(e))

        with action2:

            with st.popover("Reset Password", use_container_width=True):

                new_reset_password = st.text_input(
                    "New password",
                    type="password",
                    key="admin_reset_password"
                )

                if st.button(
                    "Confirm Password Reset",
                    use_container_width=True
                ):

                    try:
                        reset_user_password(
                            selected_user,
                            new_reset_password
                        )
                        st.success("Password reset successfully.")

                    except Exception as e:
                        st.error(str(e))

        with action3:

            with st.popover("Delete Account", use_container_width=True):

                st.warning(
                    f"Delete account '{selected_user}' permanently?"
                )

                confirm_delete = st.checkbox(
                    "I confirm this deletion.",
                    key="confirm_delete_user"
                )

                if st.button(
                    "Confirm Delete",
                    disabled=not confirm_delete,
                    use_container_width=True
                ):

                    try:
                        delete_user(
                            selected_user,
                            current_admin
                        )
                        st.success("Account deleted.")
                        st.rerun()

                    except Exception as e:
                        st.error(str(e))


# ==================================================
# AUTOMATION PAGE
# ==================================================

def automation_page():

    render_hero(
        "WORKSPACE / LEAD OPERATIONS",
        "Lead Automation",
        "Synchronize verified Merrito leads with your Google Spreadsheet."
    )

    # GOOGLE SHEETS CONNECTION

    with st.sidebar:

        st.markdown(
            '<div class="side-label">Google Sheets</div>',
            unsafe_allow_html=True
        )

        sheet_id = st.text_input(
            "Google Spreadsheet ID",
            label_visibility="collapsed",
            placeholder="Google Spreadsheet ID",
            value=(
                st.session_state.sheet_id
                or os.getenv("GOOGLE_SHEET_ID", "")
            ),
            key="sheet_id_input"
        )

        st.session_state.sheet_id = sheet_id

        if st.button(
            "Test Connection",
            icon=":material/cable:",
            use_container_width=True
        ):

            try:

                if not sheet_id.strip():
                    raise ValueError("Enter a Spreadsheet ID first.")

                client = get_client()

                tabs = list_spreadsheets_tabs(
                    client,
                    sheet_id
                )

                st.session_state.tabs = tabs

                st.success(
                    f"Connected successfully. {len(tabs)} tabs found."
                )

            except Exception as e:
                st.error(f"Connection failed: {e}")

        if st.session_state.tabs:

            st.caption("Available worksheet tabs")

            for tab in st.session_state.tabs:
                st.write(f"• {tab}")


    # WORKFLOW OVERVIEW

    st.markdown(
        '<div class="section-heading">How it works</div>',
        unsafe_allow_html=True
    )

    workflow = [
        ("01", "Upload", "Upload your Merrito export."),
        ("02", "Verify", "Match leads across worksheet tabs."),
        ("03", "Update", "Update verified lead statuses only.")
    ]

    workflow_cols = st.columns(3)

    for col, item in zip(workflow_cols, workflow):

        with col:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="page-eyebrow">STEP {item[0]}</div>
                    <div class="section-heading">{item[1]}</div>
                    <div class="metric-label">{item[2]}</div>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.write("")

    # UPLOAD SECTION

    with st.container(border=True):

        st.markdown(
            """
            <div class="section-heading">Upload Merrito Data</div>
            <div class="section-description">
                Choose the latest Excel or CSV export from Merrito.
            </div>
            """,
            unsafe_allow_html=True
        )

        uploaded = st.file_uploader(
            "Upload your file",
            type=["xlsx", "xls", "csv"],
            help="Supported formats: XLSX, XLS and CSV"
        )

        current_file_hash = None
        preview = None
        total_rows = 0

        if uploaded:

            file_bytes = uploaded.getvalue()

            current_file_hash = hashlib.sha256(
                file_bytes
            ).hexdigest()

            if (
                st.session_state.processed_file_hash
                != current_file_hash
            ):
                st.session_state.result = None
                st.session_state.processing_time = None

            try:

                if uploaded.name.lower().endswith(".csv"):

                    preview = pd.read_csv(
                        uploaded,
                        dtype=str
                    ).fillna("")

                else:

                    preview = pd.read_excel(
                        uploaded,
                        dtype=str
                    ).fillna("")

                total_rows = len(preview)

                st.success(
                    f"File ready: {uploaded.name} · {total_rows:,} rows"
                )

                with st.expander(
                    "Preview uploaded data",
                    expanded=False
                ):

                    st.dataframe(
                        preview,
                        use_container_width=True,
                        height=350,
                        hide_index=True
                    )

                uploaded.seek(0)

            except Exception as e:

                st.error(
                    f"Could not read the uploaded file: {e}"
                )

                preview = None
                total_rows = 0

    # PROCESSING ACTION

    st.write("")

    process_col, info_col = st.columns([1, 2])

    with process_col:

        process_clicked = st.button(
            "Start Lead Processing",
            type="primary",
            use_container_width=True,
            disabled=(
                not bool(st.session_state.sheet_id.strip())
                or preview is None
            )
        )

    with info_col:

        st.caption(
            "Only verified lead_status cells will be modified. "
            "Other spreadsheet columns and rows remain untouched."
        )

    if process_clicked:

        start_time = time.perf_counter()

        progress_bar = st.progress(
            0,
            text="Preparing to process..."
        )

        status_text = st.empty()
        timer_text = st.empty()

        try:

            client = get_client()

            status_text.info("Connecting to Google Sheets...")

            uploaded.seek(0)

            status_text.info(
                f"Processing {total_rows:,} uploaded records..."
            )

            def update_progress(processed, total):

                percentage = (
                    int((processed / total) * 100)
                    if total > 0
                    else 100
                )

                progress_bar.progress(
                    percentage,
                    text=(
                        f"Processing {processed:,} / "
                        f"{total:,} records ({percentage}%)"
                    )
                )

                elapsed = time.perf_counter() - start_time

                status_text.info(
                    f"Records processed: {processed:,} / {total:,}"
                )

                timer_text.caption(
                    f"Elapsed time: {elapsed:.1f} seconds"
                )

            result = run_langchain_agent(
                uploaded,
                uploaded.name,
                client,
                st.session_state.sheet_id,
                progress_callback=update_progress
            )

            elapsed_time = time.perf_counter() - start_time

            st.session_state.result = result
            st.session_state.processed_file_hash = current_file_hash
            st.session_state.processing_time = elapsed_time

            progress_bar.progress(
                100,
                text="Processing completed"
            )

            status_text.success(
                "Lead processing completed successfully!"
            )

            timer_text.success(
                f"Total time: {elapsed_time:.2f} seconds"
            )

        except Exception as e:

            elapsed_time = time.perf_counter() - start_time

            status_text.error(f"Processing failed: {e}")

            timer_text.caption(
                f"Time before failure: {elapsed_time:.2f} seconds"
            )

    # RESULTS DASHBOARD

    if (
        st.session_state.result is not None
        and current_file_hash is not None
        and st.session_state.processed_file_hash == current_file_hash
    ):

        result = st.session_state.result
        summary = result["summary"]

        st.divider()

        render_hero(
            "PROCESSING REPORT",
            "Execution Summary",
            "Review the outcome of your lead synchronization."
        )

        result_metrics = [
            ("TOTAL RECORDS", summary["processed"]),
            ("SUCCESSFULLY UPDATED", summary["updated"]),
            ("NOT FOUND", summary["not_found"]),
            ("NEEDS REVIEW", summary["ambiguous"])
        ]

        result_cols = st.columns(4)

        for col, item in zip(result_cols, result_metrics):

            with col:

                st.markdown(
                    f"""
                    <div class="metric-card">
                        <div class="metric-label">{item[0]}</div>
                        <div class="metric-value">{item[1]:,}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        st.write("")

        if st.session_state.processing_time is not None:

            st.caption(
                f"Execution time: "
                f"{st.session_state.processing_time:.2f} seconds"
            )

        st.success(
            "Only verified lead_status cells were changed. "
            "No rows or other columns were edited."
        )

        report_sections = [
            ("updated_records", "Updated Records"),
            ("not_found_records", "Students Not Found"),
            ("ambiguous_records", "Needs Manual Review"),
            ("errors", "Processing Errors")
        ]

        st.markdown(
            """
            <div class="section-heading">Detailed Reports</div>
            <div class="section-description">
                View or download the individual processing reports.
            </div>
            """,
            unsafe_allow_html=True
        )

        for key, label in report_sections:

            data = result.get(key, [])

            with st.expander(
                f"{label} · {len(data):,}",
                expanded=False
            ):

                if data:

                    report_df = pd.DataFrame(data)

                    st.dataframe(
                        report_df,
                        use_container_width=True,
                        hide_index=True
                    )

                    csv_data = report_df.to_csv(
                        index=False
                    ).encode("utf-8-sig")

                    st.download_button(
                        label=f"Download {label} CSV",
                        data=csv_data,
                        file_name=f"{key}.csv",
                        mime="text/csv",
                        key=(
                            f"download_{key}_"
                            f"{current_file_hash[:12]}"
                        )
                    )

                else:
                    st.caption("No records in this category.")

        st.divider()

        if st.button(
            "Clear Processing Results",
            type="secondary"
        ):

            st.session_state.result = None
            st.session_state.processed_file_hash = None
            st.session_state.processing_time = None

            st.rerun()

    st.write("")

    st.caption(
        "Safety-first matching: records that cannot be confidently "
        "verified are never automatically updated."
    )


# ==================================================
# APPLICATION NAVIGATION
# ==================================================

if st.session_state.auth_user is None:

    login_page()

else:

    current_user = st.session_state.auth_user

    is_admin = current_user["role"] == "admin"
    page = st.session_state.page if is_admin else "Lead Automation"

    with st.sidebar:

        st.markdown(
            '<div class="side-label">Workspace</div>',
            unsafe_allow_html=True
        )

        nav_items = [("Lead Automation", ":material/bolt:", "nav_leads")]

        if is_admin:
            nav_items.append(
                ("Admin Panel", ":material/group:", "nav_admin")
            )

        for name, icon, key in nav_items:
            st.button(
                name,
                icon=icon,
                key=key,
                type="primary" if page == name else "secondary",
                use_container_width=True,
                on_click=set_page,
                args=(name,)
            )

    if page == "Admin Panel":
        admin_panel()

    else:
        automation_page()

    # Profile and Sign Out sit at the bottom of the sidebar

    with st.sidebar:

        with st.container(key="side_footer"):

            user_name = str(current_user["user_id"])

            st.markdown(
                f"""
                <div class="user-card">
                    <div class="user-avatar">{html.escape(user_name[:1].upper())}</div>
                    <div>
                        <div class="user-name" title="{html.escape(user_name)}">{html.escape(user_name)}</div>
                        <div class="user-role">{html.escape(current_user["role"].capitalize())}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

            theme_switch()

            if st.button(
                "Sign Out",
                key="signout_button",
                icon=":material/logout:",
                use_container_width=True
            ):

                st.session_state.auth_user = None
                st.session_state.result = None
                st.session_state.processed_file_hash = None
                st.session_state.processing_time = None
                st.session_state.tabs = []
                st.session_state.page = "Lead Automation"

                st.rerun()


# ==================================================
# FOOTER
# ==================================================

render_footer()
