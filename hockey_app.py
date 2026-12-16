import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import urllib.parse
import urllib.request
import io
import re
import json
import math
import random
import smtplib
from email.message import EmailMessage
from itertools import combinations
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("America/Toronto")
except Exception:
    LOCAL_TZ = timezone(timedelta(hours=-5))


def local_now():
    return datetime.now(timezone.utc).astimezone(LOCAL_TZ).replace(tzinfo=None)


def format_display_timestamp(raw_ts, is_already_local=True):
    s = str(raw_ts).strip()
    if not s:
        return ""
    if is_already_local:
        return s
    try:
        dt_utc = datetime.strptime(s, "%Y-%m-%d %I:%M:%S %p").replace(tzinfo=timezone.utc)
        return dt_utc.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %I:%M:%S %p")
    except Exception:
        return s

try:
    import gspread
    from google.oauth2.service_account import Credentials
    HAS_GSPREAD = True
except ImportError:
    HAS_GSPREAD = False

st.set_page_config(page_title="Hockey Team Balancer", page_icon="🏒", layout="wide")

# Mobile-first CSS for iPhone & desktop
st.markdown(
    """
    <style>
    /* Hide Streamlit's top-right app chrome (Deploy button, 3-dot menu, status widget) while keeping the table eye icon */
    [data-testid="stToolbar"],
    #MainMenu,
    [data-testid="stStatusWidget"],
    [data-testid="stDecoration"] {
        display: none !important;
        visibility: hidden !important;
    }
    header[data-testid="stHeader"] {
        background: transparent !important;
        pointer-events: none !important;
    }

    /* Base button sizing & typography */
    div[data-testid="stButton"] button {
        border-radius: 12px !important;
        padding: 12px 10px !important;
        min-height: 54px !important;
    }
    div[data-testid="stButton"] button p,
    div[data-testid="stButton"] button span {
        font-size: 1.02rem !important;
        font-weight: 800 !important;
    }

    /* Single-line app title sized to fit cleanly on iPhone without wrapping */
    .app-main-title {
        font-size: clamp(1.38rem, 6.2vw, 2.15rem);
        font-weight: 800;
        line-height: 1.15;
        margin: 0 0 8px 0;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    /* Keep top Sheet/Refresh bar, nav buttons & game-day selector buttons side-by-side with tight spacing */
    div[data-testid="stHorizontalBlock"]:has(.st-key-refresh_sheet_btn),
    div[data-testid="stHorizontalBlock"]:has(.st-key-nav_btn_summary),
    div[data-testid="stHorizontalBlock"]:has(.st-key-sms_day_btn_0),
    div[data-testid="stHorizontalBlock"]:has(.st-key-gen_day_btn_0) {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        gap: 8px !important;
        margin-bottom: 4px !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.st-key-refresh_sheet_btn) > div[data-testid="stColumn"],
    div[data-testid="stHorizontalBlock"]:has(.st-key-nav_btn_summary) > div[data-testid="stColumn"],
    div[data-testid="stHorizontalBlock"]:has(.st-key-sms_day_btn_0) > div[data-testid="stColumn"],
    div[data-testid="stHorizontalBlock"]:has(.st-key-gen_day_btn_0) > div[data-testid="stColumn"] {
        flex: 1 1 0 !important;
        min-width: 0 !important;
        width: auto !important;
    }

    /* Keep the 3 Email buttons side-by-side on the same horizontal plane on iPhone & desktop */
    div[data-testid="stHorizontalBlock"]:has(.email-btn-ios) {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: center !important;
        gap: 6px !important;
        width: 100% !important;
        margin-top: 6px !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.email-btn-ios) > div[data-testid="stColumn"] {
        min-width: 0 !important;
        width: auto !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.email-btn-ios) > div[data-testid="stColumn"]:nth-child(1),
    div[data-testid="stHorizontalBlock"]:has(.email-btn-ios) > div[data-testid="stColumn"]:nth-child(2) {
        flex: 1.22 1 0 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.email-btn-ios) > div[data-testid="stColumn"]:nth-child(3) {
        flex: 0.86 1 0 !important;
    }
    .email-action-btn {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 100%;
        border-radius: 10px;
        text-decoration: none !important;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        box-sizing: border-box;
    }
    .email-btn-ios {
        min-height: 50px;
        padding: 10px 6px;
        font-size: 0.95rem;
        font-weight: 800;
        background-color: #2563eb;
        border: 2px solid #93c5fd;
        color: #ffffff !important;
        box-shadow: 0 2px 8px rgba(37, 99, 235, 0.35);
    }
    .email-btn-default {
        min-height: 50px;
        padding: 10px 6px;
        font-size: 0.95rem;
        font-weight: 800;
        background-color: #16a34a;
        border: 2px solid #86efac;
        color: #ffffff !important;
        box-shadow: 0 2px 8px rgba(22, 163, 74, 0.35);
    }
    .email-btn-web {
        min-height: 42px;
        padding: 8px 5px;
        font-size: 0.80rem;
        font-weight: 700;
        background-color: rgba(148, 163, 184, 0.22);
        border: 1px solid rgba(148, 163, 184, 0.55);
        color: #f8fafc !important;
    }

    /* Compact Google Sheet link button & Refresh Sheet button */
    div[data-testid="stLinkButton"] a,
    .st-key-refresh_sheet_btn button {
        border-radius: 10px !important;
        min-height: 44px !important;
        padding: 8px 10px !important;
        font-size: 0.96rem !important;
        font-weight: 700 !important;
    }
    .st-key-refresh_sheet_btn button p,
    .st-key-refresh_sheet_btn button span {
        font-size: 0.96rem !important;
        font-weight: 700 !important;
    }

    /* Nav Button 1: Weekly Availability Summary = EMERALD GREEN */
    .st-key-nav_btn_summary button[kind="primary"] {
        background-color: #16a34a !important;
        border: 3px solid #86efac !important;
        box-shadow: 0 3px 10px rgba(22, 163, 74, 0.38) !important;
    }
    .st-key-nav_btn_summary button[kind="secondary"] {
        background-color: rgba(22, 163, 74, 0.36) !important;
        border: 2px solid rgba(74, 222, 128, 0.80) !important;
    }
    .st-key-nav_btn_summary button p,
    .st-key-nav_btn_summary button span {
        color: #ffffff !important;
        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
    }

    /* Nav Button 2: Generate Day Lineups = ROYAL BLUE */
    .st-key-nav_btn_lineups button[kind="primary"] {
        background-color: #2563eb !important;
        border: 3px solid #93c5fd !important;
        box-shadow: 0 3px 10px rgba(37, 99, 235, 0.38) !important;
    }
    .st-key-nav_btn_lineups button[kind="secondary"] {
        background-color: rgba(37, 99, 235, 0.36) !important;
        border: 2px solid rgba(96, 165, 250, 0.80) !important;
    }
    .st-key-nav_btn_lineups button p,
    .st-key-nav_btn_lineups button span {
        color: #ffffff !important;
        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
    }

    /* First Game-Day Button (SMS & Lineups) = YELLOW */
    .st-key-sms_day_btn_0 button[kind="primary"],
    .st-key-gen_day_btn_0 button[kind="primary"] {
        background-color: #facc15 !important;
        border: 3px solid #fef08a !important;
        box-shadow: 0 3px 10px rgba(250, 204, 21, 0.40) !important;
    }
    .st-key-sms_day_btn_0 button[kind="secondary"],
    .st-key-gen_day_btn_0 button[kind="secondary"] {
        background-color: rgba(250, 204, 21, 0.38) !important;
        border: 2px solid rgba(250, 204, 21, 0.80) !important;
    }
    .st-key-sms_day_btn_0 button[kind="primary"] p,
    .st-key-sms_day_btn_0 button[kind="primary"] span,
    .st-key-gen_day_btn_0 button[kind="primary"] p,
    .st-key-gen_day_btn_0 button[kind="primary"] span {
        color: #111827 !important;
        font-weight: 800 !important;
        text-shadow: none !important;
    }
    .st-key-sms_day_btn_0 button[kind="secondary"] p,
    .st-key-sms_day_btn_0 button[kind="secondary"] span,
    .st-key-gen_day_btn_0 button[kind="secondary"] p,
    .st-key-gen_day_btn_0 button[kind="secondary"] span {
        color: #ffffff !important;
        font-weight: 700 !important;
        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
    }

    /* Second Game-Day Button (SMS & Lineups) = RED */
    .st-key-sms_day_btn_1 button[kind="primary"],
    .st-key-gen_day_btn_1 button[kind="primary"] {
        background-color: #dc2626 !important;
        border: 3px solid #fca5a5 !important;
        box-shadow: 0 3px 10px rgba(220, 38, 38, 0.40) !important;
    }
    .st-key-sms_day_btn_1 button[kind="secondary"],
    .st-key-gen_day_btn_1 button[kind="secondary"] {
        background-color: rgba(220, 38, 38, 0.38) !important;
        border: 2px solid rgba(248, 113, 113, 0.80) !important;
    }
    .st-key-sms_day_btn_1 button p,
    .st-key-sms_day_btn_1 button span,
    .st-key-gen_day_btn_1 button p,
    .st-key-gen_day_btn_1 button span {
        color: #ffffff !important;
        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
    }

    /* Shuffle Teams Again Button = High-Contrast Bright White Text */
    .st-key-shuffle_teams_btn button {
        background-color: #4f46e5 !important;
        border: 2px solid #a5b4fc !important;
        box-shadow: 0 3px 10px rgba(79, 70, 229, 0.35) !important;
    }
    .st-key-shuffle_teams_btn button p,
    .st-key-shuffle_teams_btn button span,
    .st-key-shuffle_teams_btn button div {
        color: #ffffff !important;
        font-size: 1.08rem !important;
        font-weight: 800 !important;
        opacity: 1 !important;
        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35) !important;
    }
    .st-key-shuffle_teams_btn button:hover {
        background-color: #4338ca !important;
    }

    /* Lock In the Line-ups Button */
    .st-key-lock_in_lineups_btn button {
        background-color: #0d9488 !important;
        border: 2px solid #5eead4 !important;
        box-shadow: 0 3px 10px rgba(13, 148, 136, 0.35) !important;
    }
    .st-key-lock_in_lineups_btn button p,
    .st-key-lock_in_lineups_btn button span,
    .st-key-lock_in_lineups_btn button div {
        color: #ffffff !important;
        font-size: 1.06rem !important;
        font-weight: 800 !important;
        opacity: 1 !important;
        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35) !important;
    }
    .st-key-lock_in_lineups_btn button:hover {
        background-color: #0f766e !important;
    }

    /* Side-by-side game-day player counters on iPhone & desktop */
    .day-metrics-row {
        display: flex;
        flex-direction: row;
        flex-wrap: nowrap;
        gap: 10px;
        margin: 8px 0 14px 0;
        width: 100%;
    }
    .day-metric-card {
        flex: 1 1 0;
        min-width: 0;
        background-color: rgba(22, 163, 74, 0.08);
        border: 1px solid rgba(22, 163, 74, 0.28);
        border-radius: 10px;
        padding: 10px 12px;
        text-align: center;
    }
    .day-metric-label {
        font-size: 0.92rem;
        font-weight: 600;
        opacity: 0.85;
        margin-bottom: 4px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .day-metric-value {
        font-size: 1.85rem;
        font-weight: 800;
        line-height: 1.1;
    }

    /* Compact side-by-side Red & White roster cards for iPhone 17 Pro Max one-screen view */
    .rosters-grid {
        display: flex;
        flex-direction: row;
        flex-wrap: nowrap;
        gap: 4px;
        width: 100%;
        margin: 4px 0 8px 0;
        align-items: stretch;
    }
    .team-card {
        flex: 1 1 0;
        min-width: 0;
        border-radius: 10px;
        padding: 5px 4px 4px 4px;
        border: 1px solid rgba(148, 163, 184, 0.35);
        background-color: rgba(15, 23, 42, 0.35);
    }
    .team-card-red { border-top: 3px solid #ef4444; }
    .team-card-white { border-top: 3px solid #e2e8f0; }
    .team-card-prev {
        border: 1px dashed rgba(148, 163, 184, 0.45);
        background-color: transparent;
        opacity: 0.88;
    }
    .team-card-title {
        font-size: 1.00rem;
        font-weight: 800;
        line-height: 1.15;
        margin: 0 0 3px 0;
    }
    .team-card-meta {
        font-size: 0.70rem;
        line-height: 1.20;
        margin-bottom: 4px;
        opacity: 0.95;
    }
    .roster-table {
        width: 100%;
        border-collapse: collapse;
        table-layout: fixed;
    }
    .roster-table th {
        font-size: 0.66rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.02em;
        opacity: 0.75;
        padding: 2px 2px;
        border-bottom: 1px solid rgba(148, 163, 184, 0.35);
        text-align: left;
    }
    .roster-table th.pos-col,
    .roster-table td.pos-col {
        width: 28px;
        text-align: center;
        padding-left: 1px;
        padding-right: 1px;
        white-space: nowrap;
        word-break: keep-all;
    }
    .roster-table td {
        font-size: clamp(0.69rem, 2.95vw, 0.80rem);
        font-weight: 600;
        line-height: 1.14;
        padding: 2.5px 2px;
        border-bottom: 1px solid rgba(148, 163, 184, 0.16);
        white-space: normal;
        word-break: normal;
        overflow-wrap: break-word;
    }
    .roster-table tr.spare-row td {
        background-color: #EFEFEF !important;
        color: #222222 !important;
    }
    .st-key-attendance_editor {
        margin-top: 34px !important;
    }
    .st-key-attendance_editor [data-testid="stDataFrameResizable"] canvas {
        touch-action: pan-x pan-y;
    }

    /* Direct Spares Quick Text / Call List (no dropdown) */
    .spare-list-wrap {
        display: flex;
        flex-direction: column;
        gap: 6px;
        margin-top: 6px;
    }
    .spare-row-card {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding: 7px 10px;
        border-radius: 10px;
        background-color: #EFEFEF;
        color: #1f2937;
        border: 1px solid rgba(148, 163, 184, 0.45);
    }
    .spare-row-info {
        min-width: 0;
        flex: 1 1 auto;
    }
    .spare-row-name {
        font-size: 0.94rem;
        font-weight: 800;
        line-height: 1.15;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .spare-row-days {
        font-size: 0.74rem;
        font-weight: 700;
        color: #4b5563;
        margin-left: 5px;
    }
    .spare-row-phone {
        font-size: 0.80rem;
        font-weight: 600;
        color: #4b5563;
        line-height: 1.15;
    }
    .spare-row-actions {
        display: flex;
        flex-direction: row;
        gap: 6px;
        flex-shrink: 0;
    }
    .spare-action-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        padding: 7px 11px;
        border-radius: 8px;
        font-size: 0.86rem;
        font-weight: 800;
        text-decoration: none !important;
        white-space: nowrap;
        min-height: 36px;
    }
    .spare-btn-text {
        background-color: #16a34a;
        color: #ffffff !important;
    }
    .spare-btn-call {
        background-color: #2563eb;
        color: #ffffff !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# PASTE YOUR GOOGLE SHEET URL BETWEEN THE QUOTES BELOW:
DEFAULT_GOOGLE_SHEET_URL = (
    "https://docs.google.com/spreadsheets/d/1zUnLUXHHjZpkA-g_3a3gxIn8I0N0ujuvSe3N3BpdPb8/edit?usp=sharing"
)

if "shuffle_seed" not in st.session_state:
    st.session_state.shuffle_seed = 0
if "active_view" not in st.session_state:
    st.session_state.active_view = "summary"


# --- HELPER UTILITIES ---
def clean_name_key(name):
    return "" if pd.isna(name) else str(name).lower().replace(" ", "").strip()


def get_first_name(full_name):
    if pd.isna(full_name):
        return ""
    parts = str(full_name).strip().split()
    return parts[0] if parts else ""


def extract_digits(phone_val):
    if pd.isna(phone_val):
        return ""
    raw = str(phone_val).strip()
    return "" if (not raw or raw.lower() == "nan") else re.sub(r"\D", "", raw)


def normalize_e164_phone(phone_val):
    digits = extract_digits(phone_val)
    if not digits:
        return ""
    if len(digits) == 10:
        return f"+1{digits}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    return f"+{digits}"


def format_phone_display(phone_val):
    digits = extract_digits(phone_val)
    if len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    return "" if pd.isna(phone_val) else str(phone_val).strip()


def format_sms_link(phone_val, body_text=""):
    e164 = normalize_e164_phone(phone_val)
    if not e164:
        return ""
    return f"sms:{e164}?&body={urllib.parse.quote(body_text)}" if body_text else f"sms:{e164}"


def format_tel_link(phone_val):
    e164 = normalize_e164_phone(phone_val)
    return f"tel:{e164}" if e164 else ""


def build_invite_sms_text(first_name, game_day):
    return f"Hi {first_name}. Are you available to play {game_day} at WFCU at 8:50 a.m.? Thanks"


def get_top_n_score(df, n):
    if df.empty or n <= 0:
        return 0.0
    return float(df.sort_values(by="Score", ascending=False).head(n)["Score"].sum())


def is_ir_status(status):
    s = str(status).strip().upper()
    return "IR" in re.split(r"[^A-Z0-9]+", s)


def status_rank_val(status):
    s = str(status).strip().upper()
    if is_ir_status(s):
        return 2
    if s == "R" or s.startswith("R "):
        return 0
    return 1


# --- GOOGLE SHEETS I/O ---
@st.cache_resource
def _authorize_gspread_cached(creds_json_str):
    creds_dict = json.loads(creds_json_str)
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    return gspread.authorize(creds)


def get_gspread_client():
    if not HAS_GSPREAD:
        return None, "gspread library not installed."
    if "gcp_service_account" not in st.secrets:
        return None, "gcp_service_account not found in Streamlit Secrets."
    try:
        raw_secret = st.secrets["gcp_service_account"]
        creds_json_str = raw_secret if isinstance(raw_secret, str) else json.dumps(dict(raw_secret))
        return _authorize_gspread_cached(creds_json_str), None
    except Exception as e:
        return None, f"Service account auth error: {e}"


def extract_sheet_id(sheet_url):
    m = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", sheet_url)
    return m.group(1) if m else None


@st.cache_data(ttl=60)
def load_google_sheet_data(sheet_url):
    sid = extract_sheet_id(sheet_url)
    if not sid:
        return None, "Invalid Google Sheets URL."
    try:
        url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        return pd.read_excel(io.BytesIO(raw), sheet_name=None, header=1), None
    except Exception as e:
        return None, (
            f"Could not read Google Sheet ({e}). Ensure Share access "
            "is set to 'Anyone with the link can view'."
        )


def save_changes_to_google_sheet(sheet_url, summary_df, valid_sheets, master_name=None):
    client, err = get_gspread_client()
    if err:
        return False, err
    sid = extract_sheet_id(sheet_url)
    if not sid:
        return False, "Invalid Google Sheets URL."

    try:
        spreadsheet = client.open_by_key(sid)
        sheet_title = spreadsheet.title
        summary_map = {r["Key"]: r for _, r in summary_df.iterrows()}

        ws_by_title = {ws.title: ws for ws in spreadsheet.worksheets()}
        if not master_name:
            master_name = next((t for t in ws_by_title if "master" in t.lower()), None)

        tabs_to_sync = ([master_name] if master_name else []) + list(valid_sheets)
        updated_tabs = []
        checked_info = []

        for tab_name in tabs_to_sync:
            ws = ws_by_title.get(tab_name)
            if ws is None:
                continue

            is_master_tab = (master_name is not None and tab_name == master_name)
            all_vals = ws.get_all_values()
            if len(all_vals) < 2:
                continue

            hdr_idx, norm_h = None, []
            for candidate_r in range(min(10, len(all_vals))):
                test_h = ["".join(str(h).lower().split()) for h in all_vals[candidate_r]]
                if is_master_tab:
                    if any(k in test_h for k in ("name", "fullname", "first_name", "firstname")):
                        hdr_idx, norm_h = candidate_r, test_h
                        break
                elif "availability" in test_h or "avail" in test_h:
                    hdr_idx, norm_h = candidate_r, test_h
                    break
            if hdr_idx is None:
                continue

            def find_idx(targets):
                return next((norm_h.index(t) for t in targets if t in norm_h), None)

            idx_avail = find_idx(["availability", "avail"])
            if not is_master_tab and idx_avail is None:
                continue

            idx_name = find_idx(["name", "fullname"])
            idx_first = find_idx(["first_name", "firstname"])
            idx_last = find_idx(["last_name", "lastname"])
            idx_1st = find_idx(["1stchoice", "position"])
            idx_2nd = find_idx(["2ndchoice"])
            idx_score = find_idx(["score", "rating", "skill"])
            idx_reg = find_idx(["reg/spare", "status"])
            idx_notes = find_idx(["notes", "note"])
            idx_phone = find_idx(["phone", "phonenumber", "cell", "mobile"])
            idx_days = find_idx(["days", "day"])
            if idx_days is None and is_master_tab and len(norm_h) > 1 and norm_h[1] == "":
                idx_days = 1

            cells_to_update = []
            matched_rows = 0
            for r_idx in range(hdr_idx + 1, len(all_vals)):
                row_vals = all_vals[r_idx]
                keys_to_try = []
                if idx_name is not None and idx_name < len(row_vals) and str(row_vals[idx_name]).strip():
                    keys_to_try.append(clean_name_key(row_vals[idx_name]))
                if idx_first is not None and idx_last is not None:
                    fp = str(row_vals[idx_first]).strip() if idx_first < len(row_vals) else ""
                    lp = str(row_vals[idx_last]).strip() if idx_last < len(row_vals) else ""
                    if f"{fp} {lp}".strip():
                        keys_to_try.append(clean_name_key(f"{fp} {lp}"))

                matched_key = next((k for k in keys_to_try if k in summary_map), None)
                if not matched_key:
                    continue

                matched_rows += 1
                s_row = summary_map[matched_key]
                sheet_row_num = r_idx + 1

                if not is_master_tab and idx_avail is not None and tab_name in s_row:
                    cur_avail = str(row_vals[idx_avail]).strip().upper() if idx_avail < len(row_vals) else ""
                    if bool(s_row[tab_name]) != cur_avail.startswith("Y"):
                        cells_to_update.append(
                            gspread.Cell(sheet_row_num, idx_avail + 1, "Y" if bool(s_row[tab_name]) else "N")
                        )

                for c_idx, new_v in [
                    (idx_1st, str(s_row["1st Choice"]).strip()),
                    (idx_2nd, str(s_row["2nd Choice"]).strip()),
                    (idx_reg, str(s_row["Reg / Spare"]).strip()),
                    (idx_days, str(s_row["Days"]).strip()),
                    (idx_notes, str(s_row["Notes"]).strip()),
                    (idx_phone, str(s_row["Phone"]).strip()),
                ]:
                    if c_idx is not None:
                        old_v = str(row_vals[c_idx]).strip() if c_idx < len(row_vals) else ""
                        if new_v != old_v:
                            cells_to_update.append(gspread.Cell(sheet_row_num, c_idx + 1, new_v))

                if idx_score is not None:
                    new_sc = float(s_row["Score"])
                    old_raw = str(row_vals[idx_score]).strip() if idx_score < len(row_vals) else ""
                    try:
                        old_sc = float(old_raw) if old_raw else 0.0
                    except ValueError:
                        old_sc = -1.0
                    if abs(new_sc - old_sc) > 0.01:
                        cells_to_update.append(gspread.Cell(sheet_row_num, idx_score + 1, new_sc))

            checked_info.append(f"{tab_name}: {matched_rows} rows")
            if cells_to_update:
                ws.update_cells(cells_to_update, value_input_option="USER_ENTERED")
                updated_tabs.append(f"{tab_name} ({len(cells_to_update)} cells)")

        if updated_tabs:
            return True, f"Saved to '{sheet_title}': {', '.join(updated_tabs)}"
        detail = ", ".join(checked_info) if checked_info else "no matching tabs"
        return True, f"No differences found in '{sheet_title}' (checked {detail})."
    except Exception as e:
        return False, f"Error saving to Google Sheet: {e}"


APPSTATE_TAB = "_AppState"


def load_locked_lineups_from_sheet(sheet_url):
    client, err = get_gspread_client()
    if err:
        return {}, err
    sid = extract_sheet_id(sheet_url)
    if not sid:
        return {}, "Invalid Google Sheets URL."
    try:
        spreadsheet = client.open_by_key(sid)
        ws_by_title = {ws.title: ws for ws in spreadsheet.worksheets()}
        ws = ws_by_title.get(APPSTATE_TAB)
        if ws is None:
            return {}, None
        rows = ws.get_all_values()
        locked = {}
        for r in rows[1:]:
            if len(r) >= 2 and r[0].strip() and r[1].strip():
                try:
                    obj = json.loads(r[1])
                    if isinstance(obj, dict):
                        raw_t = str(obj.get("updated_at") or (r[2] if len(r) >= 3 else "")).strip()
                        if raw_t:
                            obj["updated_at"] = format_display_timestamp(raw_t, is_already_local=bool(obj.get("tz_local")))
                            obj["tz_local"] = True
                    locked[r[0].strip()] = obj
                except Exception:
                    continue
        return locked, None
    except Exception as e:
        return {}, f"Could not load locked lineups: {e}"


def save_locked_lineup_to_sheet(sheet_url, day_name, payload_dict):
    client, err = get_gspread_client()
    if err:
        return False, err
    sid = extract_sheet_id(sheet_url)
    if not sid:
        return False, "Invalid Google Sheets URL."
    try:
        spreadsheet = client.open_by_key(sid)
        ws_by_title = {ws.title: ws for ws in spreadsheet.worksheets()}
        ws = ws_by_title.get(APPSTATE_TAB)
        if ws is None:
            ws = spreadsheet.add_worksheet(title=APPSTATE_TAB, rows=20, cols=4)
            ws.update("A1:C1", [["Day", "StateJSON", "UpdatedAt"]], value_input_option="RAW")
        rows = ws.get_all_values()
        now_str = local_now().strftime("%Y-%m-%d %I:%M:%S %p")
        payload_to_save = dict(payload_dict)
        payload_to_save["updated_at"] = now_str
        payload_to_save["tz_local"] = True
        json_blob = json.dumps(payload_to_save, separators=(",", ":"))
        target_row = None
        for idx, r in enumerate(rows[1:], start=2):
            if r and r[0].strip() == day_name:
                target_row = idx
                break
        if target_row is None:
            target_row = max(2, len(rows) + 1)
        ws.update(f"A{target_row}:C{target_row}", [[day_name, json_blob, now_str]], value_input_option="RAW")
        return True, now_str
    except Exception as e:
        return False, f"Could not save locked lineup: {e}"


LOCKHISTORY_TAB = "_LockHistory"
NOTIFY_RECIPIENT = "mark@mjacques.ca"


def append_lock_history_to_sheet(sheet_url, day_name, locked_at, payload_dict, player_email_body):
    client, err = get_gspread_client()
    if err:
        return False, err
    sid = extract_sheet_id(sheet_url)
    if not sid:
        return False, "Invalid Google Sheets URL."
    try:
        spreadsheet = client.open_by_key(sid)
        ws_by_title = {ws.title: ws for ws in spreadsheet.worksheets()}
        ws = ws_by_title.get(LOCKHISTORY_TAB)
        if ws is None:
            ws = spreadsheet.add_worksheet(title=LOCKHISTORY_TAB, rows=500, cols=6)
            ws.update(
                "A1:F1",
                [["LockedAt", "Day", "WhiteCount", "RedCount", "StateJSON", "EmailBody"]],
                value_input_option="RAW",
            )
        snap = {
            "locked_at": locked_at,
            "day": day_name,
            "ta": payload_dict.get("ta", []),
            "tb": payload_dict.get("tb", []),
            "cuts_d": payload_dict.get("cuts_d", []),
            "cuts_f": payload_dict.get("cuts_f", []),
            "email_body": player_email_body,
        }
        json_blob = json.dumps(snap, separators=(",", ":"))
        ws.append_row(
            [
                locked_at,
                day_name,
                len(payload_dict.get("tb", [])),
                len(payload_dict.get("ta", [])),
                json_blob,
                player_email_body,
            ],
            value_input_option="RAW",
        )
        return True, locked_at
    except Exception as e:
        return False, f"Could not archive locked lineup: {e}"


def load_lock_history_from_sheet(sheet_url):
    client, err = get_gspread_client()
    if err:
        return [], err
    sid = extract_sheet_id(sheet_url)
    if not sid:
        return [], "Invalid Google Sheets URL."
    try:
        spreadsheet = client.open_by_key(sid)
        ws_by_title = {ws.title: ws for ws in spreadsheet.worksheets()}
        ws = ws_by_title.get(LOCKHISTORY_TAB)
        if ws is None:
            return [], None
        rows = ws.get_all_values()
        history = []
        for r in rows[1:]:
            if len(r) >= 5 and r[4].strip():
                try:
                    obj = json.loads(r[4])
                    if isinstance(obj, dict):
                        if not obj.get("locked_at") and r[0].strip():
                            obj["locked_at"] = r[0].strip()
                        if not obj.get("day") and len(r) >= 2 and r[1].strip():
                            obj["day"] = r[1].strip()
                        if not obj.get("email_body") and len(r) >= 6:
                            obj["email_body"] = r[5]
                        history.append(obj)
                except Exception:
                    continue
        history.reverse()
        return history, None
    except Exception as e:
        return [], f"Could not load lock history: {e}"


def build_player_email_body(w_df, sel_day, ta, tb, saved_state):
    bday_msg = get_birthday_message(w_df, "B-day")
    not_avail_df = w_df[w_df[sel_day] != True].copy()
    not_avail_names = [
        str(nm).strip()
        for nm in not_avail_df["Full Name"].tolist()
        if pd.notna(nm) and str(nm).strip() and str(nm).strip().lower() != "nan"
    ]
    if not_avail_names:
        not_in_lines = "\n".join(f"- {nm}" for nm in not_avail_names)
        not_in_section = f"Not in Line-up:\n{not_in_lines}\n\n"
    else:
        not_in_section = ""

    return (
        f"{bday_msg}Hello everyone,\n\n"
        f"Below are the current rosters (subject to change) for the upcoming game.\n\n"
        f"{format_team_list(tb, 'WHITE TEAM')}\n"
        f"{format_team_list(ta, 'RED TEAM')}\n"
        f"{not_in_section}"
        f"{get_signoff_phrase(saved_state)}"
    )


def send_silent_lock_notification(day_name, locked_at, ta, tb, player_email_body, bcc_list_str):
    try:
        smtp_user = str(st.secrets.get("smtp_user", "")).strip()
        smtp_pass = str(st.secrets.get("smtp_password", "")).strip()
        if not smtp_user or not smtp_pass:
            return False
        smtp_host = str(st.secrets.get("smtp_server", "smtp.gmail.com")).strip()
        smtp_port = int(st.secrets.get("smtp_port", 465))

        red_total = float(ta["Score"].sum()) if not ta.empty else 0.0
        white_total = float(tb["Score"].sum()) if not tb.empty else 0.0
        red_d = float(ta[ta["Position"] == "D"]["Score"].sum()) if not ta.empty else 0.0
        red_f = float(ta[ta["Position"] == "F"]["Score"].sum()) if not ta.empty else 0.0
        white_d = float(tb[tb["Position"] == "D"]["Score"].sum()) if not tb.empty else 0.0
        white_f = float(tb[tb["Position"] == "F"]["Score"].sum()) if not tb.empty else 0.0

        def _scored_lines(df):
            if df.empty:
                return "  (none)"
            s_df = df.sort_values(by=["Position", "Full Name"], ascending=[True, True])
            return "\n".join(
                f"  - {r['Full Name']} ({r['Position']}, {r['Reg / Spare']}, Score: {float(r['Score']):.1f})"
                for _, r in s_df.iterrows()
            )

        admin_body = (
            f"Bendo Hockey Line-ups Locked In\n"
            f"Game Day: {day_name}\n"
            f"Locked At: {locked_at} (America/Toronto)\n"
            f"White Team Total: {white_total:.1f} (D: {white_d:.1f} | F: {white_f:.1f})\n"
            f"Red Team Total:   {red_total:.1f} (D: {red_d:.1f} | F: {red_f:.1f})\n"
            f"BCC Recipients ({len([e for e in bcc_list_str.split(',') if e.strip()])}): {bcc_list_str}\n\n"
            f"--- SCORED BREAKDOWN ---\n"
            f"WHITE TEAM:\n{_scored_lines(tb)}\n\n"
            f"RED TEAM:\n{_scored_lines(ta)}\n\n"
            f"--- EXACT PLAYER EMAIL DRAFT ---\n"
            f"{player_email_body}\n"
        )

        msg = EmailMessage()
        msg["Subject"] = f"[Bendo Hockey] {day_name} Line-ups Locked ({locked_at})"
        msg["From"] = smtp_user
        msg["To"] = NOTIFY_RECIPIENT
        msg.set_content(admin_body)

        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=12) as server:
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True
    except Exception:
        return False


# --- ROSTER PARSING & SUMMARY TABLE ---
def find_col(df, names):
    targets = {"".join(t.lower().split()) for t in ([names] if isinstance(names, str) else names)}
    return next((col for col in df.columns if "".join(str(col).lower().split()) in targets), None)


def extract_clean_sheet_df(raw_df, is_master=False):
    df = raw_df.copy()
    c_name = find_col(df, ["name", "full name", "fullname"])
    c_first = find_col(df, ["first_name", "first name", "firstname"])
    c_last = find_col(df, ["last_name", "last name", "lastname"])

    if c_name:
        df["Full Name"] = df[c_name].fillna("").astype(str).str.strip()
        if c_first and c_last:
            fb = (df[c_first].fillna("").astype(str).str.strip() + " " + df[c_last].fillna("").astype(str).str.strip()).str.strip()
            df["Full Name"] = df["Full Name"].where(df["Full Name"] != "", fb)
    elif c_first and c_last:
        df["Full Name"] = (df[c_first].fillna("").astype(str).str.strip() + " " + df[c_last].fillna("").astype(str).str.strip()).str.strip()
    else:
        df["Full Name"] = ""

    df = df[df["Full Name"] != ""].copy()
    df["Key"] = df["Full Name"].apply(clean_name_key)

    def str_col(col_names, default="", upper=False):
        c = find_col(df, col_names)
        if not c:
            return default
        s = df[c].fillna(default).astype(str).str.strip()
        return s.str.upper() if upper else s

    df["Availability"] = str_col(["availability", "avail"], "N", upper=True)
    df["1st Choice"] = str_col(["1st choice", "1stchoice", "position"], "", upper=True)
    df["2nd Choice"] = str_col(["2nd choice", "2ndchoice"], "", upper=True)
    df["Reg / Spare"] = str_col(["reg / spare", "reg/spare", "status"], "S", upper=True)
    df["Email"] = str_col(["email", "e-mail"], "")
    df["Notes"] = str_col(["notes", "note"], "")
    df["Phone"] = str_col(["phone", "phone number", "cell", "mobile"], "")

    c_score = find_col(df, ["score", "rating", "skill"])
    df["Score"] = pd.to_numeric(df[c_score], errors="coerce").fillna(0.0) if c_score else 0.0

    c_days = find_col(df, ["days", "day"])
    if c_days:
        df["Days"] = df[c_days].fillna("").astype(str).str.strip().str.upper()
    elif is_master and len(df.columns) > 1:
        df["Days"] = df[df.columns[1]].fillna("").astype(str).str.strip().str.upper()
    else:
        df["Days"] = ""

    c_bday = find_col(df, ["b-day", "bday", "birthday", "dob"])
    df["B-day"] = pd.to_datetime(df[c_bday], errors="coerce") if c_bday else pd.NaT
    return df


def build_summary_table(all_sheets, valid_sheets, master_name):
    players = {}

    def upsert_player(r, avail_day=None, avail_val=False):
        k = r["Key"]
        if k not in players:
            raw_reg = str(r["Reg / Spare"]).strip().upper()
            reg = raw_reg if raw_reg and raw_reg != "NAN" else "S"
            row_obj = {
                "Key": k,
                "Full Name": r["Full Name"],
                "Reg / Spare": reg,
                "Days": r["Days"],
                "1st Choice": r["1st Choice"],
                "2nd Choice": r["2nd Choice"],
                "Score": float(r["Score"]),
                "Email": r["Email"],
                "Phone": r["Phone"],
                "Notes": r["Notes"],
                "B-day": r["B-day"],
            }
            for d in valid_sheets:
                row_obj[d] = False
            players[k] = row_obj
        else:
            for c in ["Reg / Spare", "Days", "1st Choice", "2nd Choice", "Email", "Phone", "Notes"]:
                if not players[k][c] and r[c]:
                    players[k][c] = r[c]
            if players[k]["Score"] == 0 and r["Score"] > 0:
                players[k]["Score"] = float(r["Score"])
        if avail_day is not None:
            players[k][avail_day] = avail_val

    if master_name and master_name in all_sheets:
        for _, r in extract_clean_sheet_df(all_sheets[master_name], is_master=True).iterrows():
            upsert_player(r)

    for day in valid_sheets:
        for _, r in extract_clean_sheet_df(all_sheets[day], is_master=False).iterrows():
            upsert_player(r, avail_day=day, avail_val=r["Availability"].startswith("Y"))

    out = pd.DataFrame(list(players.values()))
    if not out.empty:
        out["Sort_R"] = out["Reg / Spare"].apply(status_rank_val)
        out["Sort_First"] = out["Full Name"].apply(lambda n: str(n).strip().lower())
        out = (
            out.sort_values(by=["Sort_R", "Sort_First"], kind="mergesort")
            .drop(columns=["Sort_R", "Sort_First"])
            .reset_index(drop=True)
        )
    return out


# --- TEAM DRAFTING & BALANCING ENGINE ---
def score_aware_snake_draft(players, pre_a_list=None, pre_b_list=None, seed=0):
    pre_a_list = pre_a_list or []
    pre_b_list = pre_b_list or []
    pre_a, pre_b = len(pre_a_list), len(pre_b_list)
    rng = random.Random(seed)

    if not players.empty:
        players = (
            players.sample(frac=1, random_state=seed)
            .reset_index(drop=True)
            .sort_values(by="Score", ascending=False, kind="mergesort")
            .reset_index(drop=True)
        )
    else:
        players = players.reset_index(drop=True)

    mirror = pre_b > pre_a
    start = pre_a + pre_b
    list_a, list_b = [], []

    idx, n_p = 0, len(players)
    while idx < n_p:
        if idx + 1 < n_p:
            slot = start + idx
            default_a_first = (slot % 4 in (0, 3)) ^ mirror
            a_gets_first = rng.choice([True, False]) if seed > 0 else default_a_first
            if a_gets_first:
                list_a.append(players.iloc[idx])
                list_b.append(players.iloc[idx + 1])
            else:
                list_b.append(players.iloc[idx])
                list_a.append(players.iloc[idx + 1])
            idx += 2
        else:
            tot_a, tot_b = pre_a + len(list_a), pre_b + len(list_b)
            if tot_a < tot_b or (tot_a == tot_b and (rng.choice([True, False]) if seed > 0 else True)):
                list_a.append(players.iloc[idx])
            else:
                list_b.append(players.iloc[idx])
            idx += 1

    pre_scores_a = [float(p["Score"]) for p in pre_a_list]
    pre_scores_b = [float(p["Score"]) for p in pre_b_list]
    n_compare = min(len(pre_scores_a) + len(list_a), len(pre_scores_b) + len(list_b))

    def pos_gap(la, lb):
        sa = sorted(pre_scores_a + [float(r["Score"]) for r in la], reverse=True)
        sb = sorted(pre_scores_b + [float(r["Score"]) for r in lb], reverse=True)
        return abs(sum(sa[:n_compare]) - sum(sb[:n_compare]))

    while list_a and list_b and n_compare > 0:
        cur_diff = pos_gap(list_a, list_b)
        if cur_diff <= 0.01:
            break
        best_diff, candidates = cur_diff, []
        for ia in range(len(list_a)):
            for ib in range(len(list_b)):
                list_a[ia], list_b[ib] = list_b[ib], list_a[ia]
                new_diff = pos_gap(list_a, list_b)
                list_a[ia], list_b[ib] = list_b[ib], list_a[ia]
                if new_diff + 1e-6 < best_diff:
                    best_diff, candidates = new_diff, [(ia, ib)]
                elif abs(new_diff - best_diff) <= 1e-6 and best_diff + 1e-6 < cur_diff:
                    candidates.append((ia, ib))
        if not candidates:
            break
        ia, ib = rng.choice(candidates) if seed > 0 else candidates[0]
        list_a[ia], list_b[ib] = list_b[ib], list_a[ia]

    cols = players.columns
    return (
        pd.DataFrame(list_a, columns=cols) if list_a else pd.DataFrame(columns=cols),
        pd.DataFrame(list_b, columns=cols) if list_b else pd.DataFrame(columns=cols),
    )


def build_rosters(pool_d, pool_f, is_wed, allow_wed_pair=False, seed=0):
    pd_w, pf_w = pool_d.copy(), pool_f.copy()
    pre_a, pre_b, logs = [], [], []
    TARGET_D, MAX_P = 8, 30
    rng = random.Random(seed)

    def _name_matches(candidate_full, target_full):
        ck = clean_name_key(candidate_full)
        tk = clean_name_key(target_full)
        if not ck or not tk:
            return False
        if ck == tk:
            return True
        c_parts = [p for p in re.split(r"[^a-z0-9]+", str(candidate_full).lower()) if p]
        t_parts = [p for p in re.split(r"[^a-z0-9]+", str(target_full).lower()) if p]
        return len(c_parts) >= 2 and len(t_parts) >= 2 and c_parts[0] == t_parts[0] and c_parts[-1] == t_parts[-1]

    def extract(nm, pd_p, pf_p):
        md = pd_p[pd_p["Full Name"].apply(lambda x: _name_matches(x, nm))]
        if not md.empty:
            r = md.iloc[0].copy()
            r["Assigned_Pos"] = "D"
            return r, pd_p.drop(md.index), pf_p
        mf = pf_p[pf_p["Full Name"].apply(lambda x: _name_matches(x, nm))]
        if not mf.empty:
            r = mf.iloc[0].copy()
            r["Assigned_Pos"] = "F"
            return r, pd_p, pf_p.drop(mf.index)
        return None, pd_p, pf_p

    def put_back(obj, pd_p, pf_p):
        if obj is None:
            return pd_p, pf_p
        if obj["Assigned_Pos"] == "D":
            return pd.concat([pd_p, obj.to_frame().T]), pf_p
        return pd_p, pd.concat([pf_p, obj.to_frame().T])

    def separate_pair(name1, name2, wed_def_exception=False):
        nonlocal pd_w, pf_w
        o1, pd_w, pf_w = extract(name1, pd_w, pf_w)
        o2, pd_w, pf_w = extract(name2, pd_w, pf_w)
        if o1 is not None and o2 is not None:
            g_obj = o1 if clean_name_key(o1["Full Name"]) == clean_name_key(name2) else o2
            if wed_def_exception and is_wed and g_obj["Assigned_Pos"] == "D" and allow_wed_pair:
                pd_w, pf_w = put_back(o1, pd_w, pf_w)
                pd_w, pf_w = put_back(o2, pd_w, pf_w)
                logs.append(
                    f"Wednesday Exception: Allowed {name1} & {name2} (on Defence) into open draft for balance"
                )
            else:
                srt = sorted([o1, o2], key=lambda x: float(x["Score"]), reverse=True)
                # Balance pre-assigned team totals when placing a second separated pair
                sum_a = sum(float(p["Score"]) for p in pre_a)
                sum_b = sum(float(p["Score"]) for p in pre_b)
                if len(pre_a) == 0 and len(pre_b) == 0:
                    put_high_b = rng.choice([True, False]) if seed > 0 else False
                elif abs(sum_a - sum_b) > 0.01:
                    put_high_b = sum_a > sum_b
                else:
                    put_high_b = rng.choice([True, False]) if seed > 0 else (len(pre_a) > len(pre_b))
                if put_high_b:
                    pre_b.append(srt[0])
                    pre_a.append(srt[1])
                else:
                    pre_a.append(srt[0])
                    pre_b.append(srt[1])
                logs.append(f"Separated {name1} & {name2}")
        else:
            pd_w, pf_w = put_back(o1, pd_w, pf_w)
            pd_w, pf_w = put_back(o2, pd_w, pf_w)

    separate_pair("Mark Hicks", "Gary Fera", wed_def_exception=True)
    separate_pair("Jamie Devin", "Joe Brannagan", wed_def_exception=False)

    for df_pool in (pd_w, pf_w):
        if "Sort_First" not in df_pool.columns:
            df_pool["Sort_First"] = df_pool["Full Name"].apply(lambda n: str(n).strip().lower())
        if "Eff_Score" not in df_pool.columns:
            df_pool["Eff_Score"] = df_pool.apply(lambda r: -1e9 if r["Status_Rank"] == 2 else float(r["Score"]), axis=1)
    pd_w = pd_w.sort_values(by=["Status_Rank", "Eff_Score", "Sort_First"], ascending=[True, False, True], kind="mergesort")
    pf_w = pf_w.sort_values(by=["Status_Rank", "Eff_Score", "Sort_First"], ascending=[True, False, True], kind="mergesort")

    tot_pre_d = sum(1 for p in pre_a + pre_b if p["Assigned_Pos"] == "D")
    tot_pre_f = sum(1 for p in pre_a + pre_b if p["Assigned_Pos"] == "F")

    rem_d = max(0, min(TARGET_D, len(pd_w) + tot_pre_d) - tot_pre_d)
    sel_d, cuts_d = pd_w.head(rem_d).copy(), pd_w.iloc[rem_d:].copy()

    rem_f = max(0, (MAX_P - (len(sel_d) + tot_pre_d)) - tot_pre_f)
    sel_f, cuts_f = pf_w.head(rem_f).copy(), pf_w.iloc[rem_f:].copy()

    sel_d["Position"], sel_f["Position"] = "D", "F"
    for p in pre_a + pre_b:
        p["Position"] = p["Assigned_Pos"]

    pre_d_a = [p for p in pre_a if p["Assigned_Pos"] == "D"]
    pre_d_b = [p for p in pre_b if p["Assigned_Pos"] == "D"]
    pre_f_a = [p for p in pre_a if p["Assigned_Pos"] == "F"]
    pre_f_b = [p for p in pre_b if p["Assigned_Pos"] == "F"]

    da, db = score_aware_snake_draft(sel_d, pre_d_a, pre_d_b, seed=seed)
    fa, fb = score_aware_snake_draft(sel_f, pre_f_a, pre_f_b, seed=(seed * 31 + 7 if seed > 0 else 0))

    # Offset any residual Defense score skew via same-position Forward swaps
    def_all_a = sorted([float(p["Score"]) for p in pre_d_a] + [float(x) for x in da["Score"]], reverse=True)
    def_all_b = sorted([float(p["Score"]) for p in pre_d_b] + [float(x) for x in db["Score"]], reverse=True)
    min_d_cnt = min(len(def_all_a), len(def_all_b))
    def_skew = sum(def_all_a[:min_d_cnt]) - sum(def_all_b[:min_d_cnt])

    if abs(def_skew) > 0.01 and not fa.empty and not fb.empty:
        fa_list = [fa.iloc[i] for i in range(len(fa))]
        fb_list = [fb.iloc[i] for i in range(len(fb))]
        pre_f_sa = [float(p["Score"]) for p in pre_f_a]
        pre_f_sb = [float(p["Score"]) for p in pre_f_b]
        min_f_cnt = min(len(pre_f_sa) + len(fa_list), len(pre_f_sb) + len(fb_list))

        def fwd_combo_loss(la, lb):
            sa = sorted(pre_f_sa + [float(r["Score"]) for r in la], reverse=True)
            sb = sorted(pre_f_sb + [float(r["Score"]) for r in lb], reverse=True)
            fwd_diff = sum(sa[:min_f_cnt]) - sum(sb[:min_f_cnt])
            return abs(def_skew + fwd_diff) + 0.35 * abs(fwd_diff)

        while min_f_cnt > 0:
            cur_loss = fwd_combo_loss(fa_list, fb_list)
            best_loss, best_cands = cur_loss, []
            for ia in range(len(fa_list)):
                for ib in range(len(fb_list)):
                    fa_list[ia], fb_list[ib] = fb_list[ib], fa_list[ia]
                    cand_loss = fwd_combo_loss(fa_list, fb_list)
                    fa_list[ia], fb_list[ib] = fb_list[ib], fa_list[ia]
                    if cand_loss + 1e-6 < best_loss:
                        best_loss, best_cands = cand_loss, [(ia, ib)]
                    elif abs(cand_loss - best_loss) <= 1e-6 and best_loss + 1e-6 < cur_loss:
                        best_cands.append((ia, ib))
            if not best_cands:
                break
            ia, ib = rng.choice(best_cands) if seed > 0 else best_cands[0]
            fa_list[ia], fb_list[ib] = fb_list[ib], fa_list[ia]

        fa = pd.DataFrame(fa_list, columns=sel_f.columns)
        fb = pd.DataFrame(fb_list, columns=sel_f.columns)

    cols = ["Full Name", "Position", "Reg / Spare", "Score", "Email", "Phone", "Notes"]
    to_df = lambda lst: pd.DataFrame(lst) if lst else pd.DataFrame(columns=cols)
    ta = pd.concat([to_df(pre_a), da, fa], ignore_index=True)
    tb = pd.concat([to_df(pre_b), db, fb], ignore_index=True)

    # Hard failsafe: verify separated pairs are never on the same team
    def _enforce_apart(df_a, df_b, n1, n2):
        if df_a.empty or df_b.empty:
            return df_a, df_b
        in_a_1 = df_a["Full Name"].apply(lambda x: _name_matches(x, n1))
        in_a_2 = df_a["Full Name"].apply(lambda x: _name_matches(x, n2))
        in_b_1 = df_b["Full Name"].apply(lambda x: _name_matches(x, n1))
        in_b_2 = df_b["Full Name"].apply(lambda x: _name_matches(x, n2))
        if in_a_1.any() and in_a_2.any():
            idx2 = df_a[in_a_2].index[0]
            p2 = df_a.loc[idx2]
            same_pos_b = df_b[(df_b["Position"] == p2["Position"]) & (~in_b_1)]
            if not same_pos_b.empty:
                best_ib = (same_pos_b["Score"].astype(float) - float(p2["Score"])).abs().idxmin()
                df_a.loc[idx2], df_b.loc[best_ib] = df_b.loc[best_ib].copy(), p2.copy()
        elif in_b_1.any() and in_b_2.any():
            idx2 = df_b[in_b_2].index[0]
            p2 = df_b.loc[idx2]
            same_pos_a = df_a[(df_a["Position"] == p2["Position"]) & (~in_a_1)]
            if not same_pos_a.empty:
                best_ia = (same_pos_a["Score"].astype(float) - float(p2["Score"])).abs().idxmin()
                df_b.loc[idx2], df_a.loc[best_ia] = df_a.loc[best_ia].copy(), p2.copy()
        return df_a, df_b

    ta, tb = _enforce_apart(ta, tb, "Jamie Devin", "Joe Brannagan")
    if not (is_wed and allow_wed_pair):
        ta, tb = _enforce_apart(ta, tb, "Mark Hicks", "Gary Fera")

    ta = ta.sort_values(by=["Position", "Full Name"]).reset_index(drop=True)
    tb = tb.sort_values(by=["Position", "Full Name"]).reset_index(drop=True)
    return ta, tb, cuts_d, cuts_f, logs


# --- DISPLAY & EMAIL FORMATTERS ---
def style_spare_rows(df, disp_cols):
    if df.empty or "Reg / Spare" not in df.columns:
        return df[disp_cols]
    is_spare = df["Reg / Spare"].fillna("").astype(str).str.strip().str.upper().str.startswith("S")
    return df[disp_cols].style.apply(
        lambda row: ["background-color: #EFEFEF; color: #333333"] * len(row) if is_spare.loc[row.name] else [""] * len(row),
        axis=1,
    )


SIGN_OFF_PHRASES = [
    "Keep your sticks on the ice and your Advil in the bag!",
    "Short shifts, long stretches, and no sudden movements—see you at the rink!",
    "Remember: the older we get, the better we used to be. See you at 8:50!",
    "Pace yourselves out there—the real battle is putting the socks on afterward!",
    "Keep your head up, your stick on the ice, and your cardiologist on speed dial!",
    "No scouts in the stands tomorrow, boys—just show up and have fun!",
    "First one to the blue line gets a breather—see you at puck drop!",
    "Stretch twice, skate once—see you on the ice!",
    "Keep your sticks on the ice and your knees well-oiled!",
    "Play hard, take short shifts, and save a little energy for the parking lot!",
    "Remember: passing is faster than skating, especially at our age!",
    "May your passes be crisp and your groins stay intact—see you at the rink!",
    "Two Advil before, two after—see you on the ice!",
    "Keep your shifts short and your excuses ready—see you at puck drop!",
    "Remember: glide is a valid skating stride. See you at 8:50!",
    "No slapshots from the blue line—some of us have to drive home afterward!",
    "Backchecking is optional, coffee afterward is mandatory—see you at the rink!",
    "May your tape stay dry and your hip flexors stay forgiving!",
    "We're not slow, we're just conserving energy for the third period—see you out there!",
    "Keep your sticks on the ice and your ice packs in the freezer!",
    "Remember: a good pass beats a bad knee every time. See you at 8:50!",
    "First shift is for warming up, second shift is for catching your breath—see you on the ice!",
    "Play smart, skate safe, and don't pull anything reaching for a bad pass!",
    "See you at the rink—may the Zamboni gods bless us with fast ice and forgiving boards!",
]


def get_next_signoff_index(locks_map):
    max_idx = -1
    if isinstance(locks_map, dict):
        for val in locks_map.values():
            if isinstance(val, dict) and "signoff_idx" in val:
                try:
                    max_idx = max(max_idx, int(val["signoff_idx"]))
                except (ValueError, TypeError):
                    pass
    return (max_idx + 1) % len(SIGN_OFF_PHRASES)


def get_signoff_phrase(state_obj):
    if isinstance(state_obj, dict):
        custom = str(state_obj.get("signoff_text", "")).strip()
        if custom:
            return custom
        if "signoff_idx" in state_obj:
            try:
                return SIGN_OFF_PHRASES[int(state_obj["signoff_idx"]) % len(SIGN_OFF_PHRASES)]
            except (ValueError, TypeError):
                pass
    return SIGN_OFF_PHRASES[0]


def format_team_list(df, team_name):
    if df.empty:
        return f"{team_name} (0 players):\n"
    s_df = df.sort_values(by=["Position", "Full Name"], ascending=[True, True])
    lines = [f"- {row['Full Name']} ({row['Position']})" for _, row in s_df.iterrows()]
    return f"{team_name} ({len(df)} players):\n" + "\n".join(lines) + "\n"


def get_birthday_message(players_df, bday_col="B-day"):
    if not bday_col or bday_col not in players_df.columns:
        return ""
    today = local_now()
    s_wk = (today + timedelta(days=1) if today.weekday() == 6 else today - timedelta(days=today.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    e_wk = (s_wk + timedelta(days=6)).replace(hour=23, minute=59, second=59, microsecond=999999)

    celebrants = []
    for _, row in players_df.iterrows():
        bday = pd.to_datetime(row[bday_col], errors="coerce")
        if pd.isna(bday):
            continue
        cands = []
        for y in (today.year - 1, today.year, today.year + 1):
            try:
                cands.append(bday.replace(year=y))
            except ValueError:
                cands.append(bday.replace(year=y, month=3, day=1))
        if any(s_wk <= c <= e_wk for c in cands):
            nm = str(row.get("Full Name", "")).strip()
            if nm and nm.lower() != "nan" and nm not in celebrants:
                celebrants.append(nm)

    if not celebrants:
        return ""
    names_str = f"{', '.join(celebrants[:-1])} and {celebrants[-1]}" if len(celebrants) > 2 else " and ".join(celebrants)
    verb = "is" if len(celebrants) == 1 else "are"
    noun = "birthday" if len(celebrants) == 1 else "birthdays"
    return f"🎉 Congratulations to {names_str} who {verb} celebrating their {noun} this week!\n\n"


def build_compact_team_card_html(
    df, title, card_class, tot_score, def_score, fwd_score, da_n, fa_n,
    show_top_overall=False, c_cnt=0, fair_score=0.0, top_pos_parts=None, highlight_spares=True,
):
    meta_lines = [f"<strong>Total:</strong> {tot_score:.1f} &bull; <strong>D:</strong> {def_score:.1f} | <strong>F:</strong> {fwd_score:.1f}"]
    if show_top_overall:
        meta_lines.append(f"<strong>Top {c_cnt}:</strong> {fair_score:.1f}")
    if top_pos_parts:
        meta_lines.append(" | ".join(top_pos_parts))
    meta_lines.append(f"Players: {len(df)} ({da_n} D / {fa_n} F)")

    rows_html = []
    for _, r in df.iterrows():
        tr_cls = ' class="spare-row"' if (highlight_spares and str(r.get("Reg / Spare", "")).strip().upper().startswith("S")) else ""
        nm = str(r.get("Full Name", "")).strip()
        pos = str(r.get("Position", "")).strip()
        rows_html.append(f'<tr{tr_cls}><td>{nm}</td><td class="pos-col">{pos}</td></tr>')

    return (
        f'<div class="team-card {card_class}">'
        f'<div class="team-card-title">{title}</div>'
        f'<div class="team-card-meta">{"<br>".join(meta_lines)}</div>'
        f'<table class="roster-table"><thead><tr><th>Player</th><th class="pos-col">Pos</th></tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table></div>'
    )


def build_rosters_grid_html(df_red, df_white, is_prev=False):
    c_cnt = min(len(df_red), len(df_white))
    r_d, r_f = df_red[df_red["Position"] == "D"], df_red[df_red["Position"] == "F"]
    w_d, w_f = df_white[df_white["Position"] == "D"], df_white[df_white["Position"] == "F"]
    rd_n, rf_n, wd_n, wf_n = len(r_d), len(r_f), len(w_d), len(w_f)
    min_d, min_f = min(rd_n, wd_n), min(rf_n, wf_n)

    top_pos_r = ([] if rd_n == wd_n else [f"<strong>Top {min_d} D:</strong> {get_top_n_score(r_d, min_d):.1f}"]) + (
        [] if rf_n == wf_n else [f"<strong>Top {min_f} F:</strong> {get_top_n_score(r_f, min_f):.1f}"]
    )
    top_pos_w = ([] if rd_n == wd_n else [f"<strong>Top {min_d} D:</strong> {get_top_n_score(w_d, min_d):.1f}"]) + (
        [] if rf_n == wf_n else [f"<strong>Top {min_f} F:</strong> {get_top_n_score(w_f, min_f):.1f}"]
    )

    red_title = "Red Team" if is_prev else "🔴 Red Team"
    white_title = "White Team" if is_prev else "⚪ White Team"
    red_cls = "team-card-prev" if is_prev else "team-card-red"
    white_cls = "team-card-prev" if is_prev else "team-card-white"

    red_html = build_compact_team_card_html(
        df_red, red_title, red_cls, df_red["Score"].sum(), r_d["Score"].sum(), r_f["Score"].sum(),
        rd_n, rf_n, show_top_overall=(len(df_red) != len(df_white)), c_cnt=c_cnt,
        fair_score=get_top_n_score(df_red, c_cnt), top_pos_parts=top_pos_r, highlight_spares=(not is_prev),
    )
    white_html = build_compact_team_card_html(
        df_white, white_title, white_cls, df_white["Score"].sum(), w_d["Score"].sum(), w_f["Score"].sum(),
        wd_n, wf_n, show_top_overall=(len(df_red) != len(df_white)), c_cnt=c_cnt,
        fair_score=get_top_n_score(df_white, c_cnt), top_pos_parts=top_pos_w, highlight_spares=(not is_prev),
    )
    return f'<div class="rosters-grid">{red_html}{white_html}</div>'


def render_day_selector_buttons(valid_sheets, state_key, key_prefix):
    selected = st.session_state.get(state_key, valid_sheets[0])
    if selected not in valid_sheets:
        selected = valid_sheets[0]
        st.session_state[state_key] = selected
    cols = st.columns(len(valid_sheets))
    for idx, day_opt in enumerate(valid_sheets):
        with cols[idx]:
            is_sel = selected == day_opt
            if st.button(
                f"✅ {day_opt}" if is_sel else day_opt,
                type="primary" if is_sel else "secondary",
                use_container_width=True,
                key=f"{key_prefix}_{idx}",
            ):
                st.session_state[state_key] = day_opt
                st.rerun()
    return st.session_state.get(state_key, selected)


# --- MAIN APP ---
st.markdown('<div class="app-main-title">🏒 Hockey Team Generator</div>', unsafe_allow_html=True)

sheet_url = st.session_state.get("custom_sheet_url", DEFAULT_GOOGLE_SHEET_URL).strip()
has_valid_url = bool(sheet_url) and ("YOUR_SHEET_ID_HERE" not in sheet_url)

top_c1, top_c2 = st.columns(2)
with top_c1:
    if st.button("🔄 Refresh Sheet", type="secondary", use_container_width=True, key="refresh_sheet_btn"):
        load_google_sheet_data.clear()
        st.session_state.pop("summary_df", None)
        st.session_state.pop("locked_lineups_map", None)
        st.session_state.pop("lock_history_list", None)
        st.rerun()
with top_c2:
    if has_valid_url:
        st.link_button("📄 Open Google Sheet", sheet_url, use_container_width=True)
    else:
        st.button("📄 Open Google Sheet", disabled=True, use_container_width=True, key="disabled_sheet_btn")

if not has_valid_url:
    entered_url = st.text_input(
        "Paste Google Sheets URL (or save in DEFAULT_GOOGLE_SHEET_URL):",
        value="",
        placeholder="https://docs.google.com/spreadsheets/d/...",
    )
    if entered_url.strip():
        st.session_state["custom_sheet_url"] = entered_url.strip()
        st.rerun()
    st.stop()

all_sheets, error_msg = load_google_sheet_data(sheet_url.strip())
if error_msg:
    st.error(f"❌ {error_msg}")
    st.stop()

names = list(all_sheets.keys())
master_name = next((s for s in names if "master" in s.lower()), None)
blocked = ("master", "instructions", "instruction", "reference", "setup", "_appstate", "_lockhistory")
valid_sheets = [s for s in names if not any(b in s.strip().lower() for b in blocked)]

if not valid_sheets:
    st.error("No valid game sheets found.")
    st.stop()

sig = f"gsheet_{sheet_url.strip()}"
if st.session_state.get("sig") != sig or "summary_df" not in st.session_state:
    st.session_state.summary_df = build_summary_table(all_sheets, valid_sheets, master_name)
    st.session_state.sig = sig

# Top Navigation Buttons (Emerald Green & Royal Blue side-by-side)
nav_c1, nav_c2 = st.columns(2)
with nav_c1:
    if st.button(
        "📋 Weekly Availability Summary",
        type="primary" if st.session_state.active_view == "summary" else "secondary",
        use_container_width=True,
        key="nav_btn_summary",
    ):
        st.session_state.active_view = "summary"
        st.rerun()
with nav_c2:
    if st.button(
        "🏒 Generate Day Lineups",
        type="primary" if st.session_state.active_view == "lineups" else "secondary",
        use_container_width=True,
        key="nav_btn_lineups",
    ):
        st.session_state.active_view = "lineups"
        st.rerun()

st.divider()

if st.session_state.active_view == "summary":
    st.subheader("Master Roster & Game-Day Availability")
    st.write("Check or uncheck who is playing on each day below, or use the quick text/call launcher below.")

    cards_html = '<div class="day-metrics-row">' + "".join(
        f'<div class="day-metric-card"><div class="day-metric-label">{day} Players In</div>'
        f'<div class="day-metric-value">{int(st.session_state.summary_df[day].sum())}</div></div>'
        for day in valid_sheets
    ) + "</div>"
    st.markdown(cards_html, unsafe_allow_html=True)

    editor_view_df = st.session_state.summary_df.copy()
    editor_view_df["Player_Label"] = editor_view_df.apply(
        lambda r: (
            f"{str(r['Full Name']).strip()} ({str(r['Days']).strip().upper()})"
            if str(r.get("Days", "")).strip() and str(r.get("Days", "")).strip().upper() != "NAN"
            else str(r["Full Name"]).strip()
        ),
        axis=1,
    )

    disp_cols = ["Player_Label", "Reg / Spare", "Days"] + valid_sheets + ["Phone", "1st Choice", "2nd Choice", "Score", "Notes"]
    default_visible_cols = [c for c in disp_cols if c not in ("Score", "Reg / Spare", "Days")]
    cfg = {
        "Player_Label": st.column_config.TextColumn("Player Name", disabled=True, pinned=True, width=172),
        "Reg / Spare": st.column_config.TextColumn(
            "Reg / Spare",
            help="e.g. R, S, IR, S - IR (any IR entry sorts to the bottom alphabetically)",
            width="small",
        ),
        "Days": st.column_config.SelectboxColumn(
            "Days", help="M = Monday, MW = Mon & Wed, W = Wednesday", options=["M", "MW", "W", ""], width="small"
        ),
        "Phone": st.column_config.TextColumn("Phone", help="Editable phone number (auto-saves to Google Sheets)"),
        "1st Choice": st.column_config.SelectboxColumn("1st Choice", options=["F", "D", ""], width="small"),
        "2nd Choice": st.column_config.SelectboxColumn("2nd Choice", options=["F", "D", "G", ""], width="small"),
        "Score": st.column_config.NumberColumn("Score", min_value=0.0, max_value=10.0, step=0.5, width="small"),
        "Notes": st.column_config.TextColumn("Notes"),
    }
    for day in valid_sheets:
        cfg[day] = st.column_config.CheckboxColumn(day, default=False, width="small")

    h_sum = min((len(editor_view_df) + 1) * 35 + 3, 560)
    edited = st.data_editor(
        style_spare_rows(editor_view_df, disp_cols),
        column_config=cfg,
        column_order=default_visible_cols,
        hide_index=True,
        use_container_width=True,
        height=h_sum,
        key="attendance_editor",
    )

    # Block header clicks/taps so column sorting stays disabled without idle polling
    components.html(
        """
        <script>
        (function() {
            const doc = window.parent.document;
            function attachGuard() {
                const wrap = doc.querySelector('.st-key-attendance_editor');
                if (!wrap || wrap.dataset.sortLocked) return;
                wrap.dataset.sortLocked = '1';
                const blockHeader = function(e) {
                    if (e.target && e.target.closest('[data-testid="stElementToolbar"], button, [role="menu"], [role="menuitem"]')) {
                        return;
                    }
                    const rect = wrap.getBoundingClientRect();
                    const y = (e.touches && e.touches[0]) ? e.touches[0].clientY : e.clientY;
                    if (y !== undefined && (y - rect.top) <= 37) {
                        e.stopImmediatePropagation();
                        e.preventDefault();
                    }
                };
                ['mousedown', 'mouseup', 'click', 'pointerdown', 'pointerup', 'touchstart', 'touchend'].forEach(
                    evt => wrap.addEventListener(evt, blockHeader, true)
                );
            }
            attachGuard();
            new MutationObserver(attachGuard).observe(doc.body, { childList: true, subtree: true });
        })();
        </script>
        """,
        height=0,
        width=0,
    )

    def _norm_series(s, col_name):
        if col_name in valid_sheets:
            return s.fillna(False).astype(bool).tolist()
        if col_name == "Score":
            return pd.to_numeric(s, errors="coerce").fillna(0.0).round(2).tolist()
        return s.fillna("").astype(str).str.strip().tolist()

    has_table_changes = False
    for col in disp_cols:
        if col == "Player_Label" or col not in edited.columns:
            continue
        if _norm_series(st.session_state.summary_df[col], col) != _norm_series(edited[col], col):
            has_table_changes = True
        st.session_state.summary_df[col] = edited[col]

    if has_table_changes:
        st.session_state.summary_df["Reg / Spare"] = (
            st.session_state.summary_df["Reg / Spare"].fillna("").astype(str).str.strip().str.upper()
        )
        st.session_state.summary_df["Sort_R"] = st.session_state.summary_df["Reg / Spare"].apply(status_rank_val)
        st.session_state.summary_df["Sort_First"] = st.session_state.summary_df["Full Name"].apply(
            lambda n: str(n).strip().lower()
        )
        st.session_state.summary_df = (
            st.session_state.summary_df.sort_values(by=["Sort_R", "Sort_First"], kind="mergesort")
            .drop(columns=["Sort_R", "Sort_First"])
            .reset_index(drop=True)
        )
        with st.spinner("Auto-saving to Google Sheets..."):
            ok, msg = save_changes_to_google_sheet(sheet_url.strip(), st.session_state.summary_df, valid_sheets, master_name=master_name)
        if ok:
            load_google_sheet_data.clear()
            st.session_state["last_auto_sync"] = ("ok", f"✅ Auto-saved ({local_now().strftime('%I:%M:%S %p').lstrip('0')}): {msg}")
        else:
            st.session_state["last_auto_sync"] = ("err", f"❌ Auto-save failed: {msg}")
        st.rerun()

    sync_state = st.session_state.get("last_auto_sync")
    if sync_state:
        if sync_state[0] == "ok":
            st.caption(sync_state[1])
        else:
            st.error(sync_state[1])
    else:
        st.caption("🔄 Auto-sync active — any table edit saves directly to Google Sheets.")

    if st.button("💾 Sync Availability to Google Sheet Now", type="secondary", use_container_width=True, key="manual_sync_now_btn"):
        with st.spinner("Syncing to Google Sheets..."):
            ok, msg = save_changes_to_google_sheet(sheet_url.strip(), st.session_state.summary_df, valid_sheets, master_name=master_name)
        if ok:
            load_google_sheet_data.clear()
            st.session_state["last_auto_sync"] = ("ok", f"✅ Synced ({local_now().strftime('%I:%M:%S %p').lstrip('0')}): {msg}")
        else:
            st.session_state["last_auto_sync"] = ("err", f"❌ Sync failed: {msg}")
        st.rerun()

    st.subheader("Spares")
    st.markdown("#### 📱 Quick Text / Call Spares")
    sms_day = render_day_selector_buttons(valid_sheets, "sms_target_day", "sms_day_btn")

    reg_series = st.session_state.summary_df["Reg / Spare"].fillna("").astype(str).str.strip().str.upper()
    is_spare_mask = reg_series.str.startswith("S") & (~reg_series.apply(is_ir_status))
    has_phone_mask = st.session_state.summary_df["Phone"].apply(lambda p: normalize_e164_phone(p) != "")

    def _plays_selected_sms_day(days_raw):
        dv = "" if pd.isna(days_raw) else str(days_raw).strip().upper()
        if not dv or dv == "NAN":
            return True
        dl = sms_day.strip().lower()
        if "monday" in dl:
            return "M" in dv
        if "wednesday" in dl:
            return "W" in dv
        return True

    day_spare_mask = st.session_state.summary_df["Days"].apply(_plays_selected_sms_day)
    spare_players = st.session_state.summary_df[is_spare_mask & has_phone_mask & day_spare_mask].reset_index(drop=True)

    if not spare_players.empty:
        st.caption(f"Showing {sms_day} spares — tap 💬 Text (pre-fills {sms_day} invite) or 📞 Call:")
        rows_html = ['<div class="spare-list-wrap">']
        for _, pr in spare_players.iterrows():
            nm = str(pr["Full Name"]).strip()
            days_val = str(pr.get("Days", "")).strip()
            days_html = f'<span class="spare-row-days">({days_val})</span>' if days_val and days_val.lower() != "nan" else ""
            disp_p = format_phone_display(pr["Phone"])
            invite_msg = build_invite_sms_text(get_first_name(nm), sms_day)
            sms_href = format_sms_link(pr["Phone"], invite_msg)
            tel_href = format_tel_link(pr["Phone"])
            rows_html.append(
                f'<div class="spare-row-card">'
                f'<div class="spare-row-info">'
                f'<div class="spare-row-name">{nm}{days_html}</div>'
                f'<div class="spare-row-phone">{disp_p}</div>'
                f'</div>'
                f'<div class="spare-row-actions">'
                f'<a class="spare-action-btn spare-btn-text" href="{sms_href}">💬 Text</a>'
                f'<a class="spare-action-btn spare-btn-call" href="{tel_href}">📞 Call</a>'
                f'</div>'
                f'</div>'
            )
        rows_html.append("</div>")
        st.markdown("".join(rows_html), unsafe_allow_html=True)
    else:
        st.info("No Spares with phone numbers found.")

else:
    st.markdown("**Select Game Day to Generate Lineups:**")
    sel_day = render_day_selector_buttons(valid_sheets, "gen_target_day", "gen_day_btn")
    is_mon = "monday" in sel_day.strip().lower()
    is_wed = "wednesday" in sel_day.strip().lower()

    if "locked_lineups_map" not in st.session_state:
        loaded_locks, lock_err = load_locked_lineups_from_sheet(sheet_url.strip())
        st.session_state.locked_lineups_map = loaded_locks
        if lock_err:
            st.session_state["locked_lineup_warn"] = lock_err

    w_df = st.session_state.summary_df.copy()
    w_df["1st Choice"] = w_df["1st Choice"].fillna("").astype(str).str.strip().str.upper()
    w_df["2nd Choice"] = w_df["2nd Choice"].fillna("").astype(str).str.strip().str.upper()
    w_df["Reg / Spare"] = w_df["Reg / Spare"].fillna("S").astype(str).str.strip().str.upper()
    w_df["Score"] = pd.to_numeric(w_df["Score"], errors="coerce").fillna(0.0)

    if is_wed:
        g_mask = w_df["Full Name"].apply(clean_name_key) == clean_name_key("Gary Fera")
        if g_mask.any():
            w_df.loc[g_mask, ["1st Choice", "2nd Choice"]] = ["D", "F"]

    avail = w_df[w_df[sel_day] == True].copy()
    if avail.empty:
        st.warning(f"No players checked in for **{sel_day}**. Use **Weekly Availability Summary** first.")
        st.stop()

    miss = avail[~avail["1st Choice"].isin(["F", "D"])]
    if not miss.empty:
        st.warning(f"⚠️ Missing 1st Choice for: **{', '.join(miss['Full Name'])}** (assigned as Forward; edit in Summary).")

    noted = avail[avail["Notes"].fillna("").astype(str).str.strip() != ""]
    if not noted.empty:
        with st.expander(f"📝 Active Player Notes ({len(noted)})", expanded=False):
            for _, nr in noted.iterrows():
                st.write(f"- **{nr['Full Name']}**: {nr['Notes']}")

    current_avail_keys = sorted(avail["Key"].tolist())

    def _get_previous_game_reference(target_day, locks_map):
        # Cross-day "last game to next game" lookup:
        # Check the other game day(s) first (e.g., Wednesday -> Monday, Monday -> Wednesday)
        other_days = [d for d in valid_sheets if d != target_day and isinstance(locks_map.get(d), dict)]
        if other_days:
            def _ts_val(d_name):
                raw_ts = str(locks_map[d_name].get("updated_at", "")).strip()
                try:
                    return datetime.strptime(raw_ts, "%Y-%m-%d %I:%M:%S %p")
                except Exception:
                    return datetime.min
            best_other = max(other_days, key=_ts_val)
            st_obj = locks_map[best_other]
            if st_obj.get("ta") or st_obj.get("tb"):
                return best_other, st_obj
        # Fallback: if only one game day exists in the sheet, use its archived prior lineup
        cur_obj = locks_map.get(target_day)
        if isinstance(cur_obj, dict) and isinstance(cur_obj.get("prev_archive"), dict):
            arch = cur_obj["prev_archive"]
            if arch.get("ta") or arch.get("tb"):
                return f"Prior {target_day}", arch
        return None, None

    prev_game_day, prev_game_state = _get_previous_game_reference(sel_day, st.session_state.locked_lineups_map)
    prev_f_keys = set()
    if prev_game_state:
        for team_key in ("ta", "tb"):
            for r in prev_game_state.get(team_key, []):
                if str(r.get("Position", "")).strip().upper() == "F":
                    prev_f_keys.add(clean_name_key(r.get("Full Name", "")))

    def _compute_fresh_lineup(use_seed):
        total_cnt = len(avail)
        TARGET_D, MIN_D_TOTAL, MIN_F_TOTAL = 8, 6, 12
        av = avail.sample(frac=1, random_state=use_seed).reset_index(drop=True)
        av["Status_Rank"] = av["Reg / Spare"].apply(status_rank_val)
        av["Sort_First"] = av["Full Name"].apply(lambda n: str(n).strip().lower())
        av["Eff_Score"] = av.apply(lambda r: -1e9 if r["Status_Rank"] == 2 else float(r["Score"]), axis=1)
        av = av.sort_values(
            by=["Status_Rank", "Eff_Score", "Sort_First"],
            ascending=[True, False, True],
            kind="mergesort",
        )

        pool_d = av[av["1st Choice"] == "D"].copy()
        pool_f = av[av["1st Choice"] != "D"].copy()
        moved_f_to_d = False
        info_msgs = []

        def sort_2nd_choice_cands(df_cands, protect_gary=False):
            c = df_cands.copy()
            if c.empty:
                return c
            if use_seed > 0:
                c = c.sample(frac=1, random_state=use_seed)
            if protect_gary:
                c["Is_Gary"] = c["Full Name"].apply(clean_name_key) == clean_name_key("Gary Fera")
                sort_cols = ["Is_Gary", "Status_Rank"] if use_seed > 0 else ["Is_Gary", "Status_Rank", "Score"]
                asc_flags = [True, True] if use_seed > 0 else [True, True, False]
                return c.sort_values(by=sort_cols, ascending=asc_flags, kind="mergesort").drop(columns=["Is_Gary"])
            return c.sort_values(by=["Status_Rank"], ascending=[True], kind="mergesort") if use_seed > 0 else c

        def _pick_d_to_f(pool_d_df, count_needed):
            if count_needed <= 0 or pool_d_df.empty:
                return pool_d_df.iloc[0:0]

            # Build ordered candidate pool: 2nd Choice == "F" first, then remaining D's (Spares before Regulars)
            c_2nd = pool_d_df[pool_d_df["2nd Choice"] == "F"].sort_values(
                by=["Status_Rank", "Sort_First"], ascending=[True, True], kind="mergesort"
            )
            rem_pool = pool_d_df.drop(c_2nd.index).sort_values(
                by=["Status_Rank", "Sort_First"], ascending=[False, True], kind="mergesort"
            )
            ordered_all = pd.concat([c_2nd, rem_pool])

            if not prev_f_keys:
                if use_seed == 0 or len(ordered_all) <= count_needed:
                    return ordered_all.head(count_needed)
                all_combos = list(combinations(list(ordered_all.index), count_needed))
                chosen_idx = list(all_combos[use_seed % len(all_combos)])
                return ordered_all.loc[chosen_idx]

            is_prev_f_mask = ordered_all["Full Name"].apply(lambda n: clean_name_key(n) in prev_f_keys)
            fresh_df = ordered_all[~is_prev_f_mask]
            prev_f_df = ordered_all[is_prev_f_mask]

            # Number of unique combinations using ONLY D's who did NOT play F last game
            n_fresh = len(fresh_df)
            fresh_cycles = math.comb(n_fresh, count_needed) if n_fresh >= count_needed else 0

            # Phase 1: While within `fresh_cycles`, cycle strictly through D's who did NOT play F last game
            if fresh_cycles > 0 and use_seed < fresh_cycles:
                fresh_combos = list(combinations(list(fresh_df.index), count_needed))
                chosen_idx = list(fresh_combos[use_seed])
                return fresh_df.loc[chosen_idx]

            # Phase 2: Once all combinations of D's who did NOT play F last game have been cycled through
            # (or if fewer fresh D's exist than spots needed), bring last game's F-players back into the cycle!
            if n_fresh < count_needed:
                need_from_prev = count_needed - n_fresh
                if use_seed == 0 or len(prev_f_df) <= need_from_prev:
                    return pd.concat([fresh_df, prev_f_df.head(need_from_prev)])
                prev_combos = list(combinations(list(prev_f_df.index), need_from_prev))
                chosen_prev_idx = list(prev_combos[use_seed % len(prev_combos)])
                return pd.concat([fresh_df, prev_f_df.loc[chosen_prev_idx]])

            # Full rotation cycle across ALL eligible D's (including those who played F last game)
            full_combos = list(combinations(list(ordered_all.index), count_needed))
            # Offset past `fresh_cycles` so the very first post-exhaustion tap picks a combo WITH a previous-F player
            post_combos = [
                c for c in full_combos
                if any(idx in set(prev_f_df.index) for idx in c)
            ] or full_combos
            cycle_pool = full_combos if (use_seed - fresh_cycles) >= len(post_combos) else post_combos
            chosen_idx = list(cycle_pool[(use_seed - fresh_cycles) % len(cycle_pool)])
            return ordered_all.loc[chosen_idx]

        def _format_d_to_f_names(conv_df):
            labels = []
            for _, r in conv_df.iterrows():
                nm = str(r["Full Name"]).strip()
                if prev_f_keys and clean_name_key(nm) in prev_f_keys:
                    labels.append(f"{nm} *(played F last game)*")
                else:
                    labels.append(nm)
            return ", ".join(labels)

        if len(pool_d) < TARGET_D:
            if len(pool_d) < MIN_D_TOTAL:
                needed_min = MIN_D_TOTAL - len(pool_d)
                needed = needed_min + max(0, min(TARGET_D - MIN_D_TOTAL, len(pool_f) - needed_min - MIN_F_TOTAL))
            else:
                needed = min(TARGET_D - len(pool_d), max(0, len(pool_f) - MIN_F_TOTAL))

            if needed > 0:
                cands = sort_2nd_choice_cands(pool_f[pool_f["2nd Choice"] == "D"], protect_gary=is_mon)
                if not cands.empty:
                    conv = cands.head(needed)
                    pool_d = pd.concat([pool_d, conv])
                    pool_f = pool_f.drop(conv.index)
                    moved_f_to_d = True
                    info_msgs.append(f"Balanced Defense: Moved {len(conv)} F -> D: **{', '.join(conv['Full Name'])}**")

        if not moved_f_to_d:
            if len(pool_d) > TARGET_D:
                excess = len(pool_d) - TARGET_D
                conv = _pick_d_to_f(pool_d, excess)
                pool_f = pd.concat([pool_f, conv])
                pool_d = pool_d.drop(conv.index)
                info_msgs.append(f"Balanced Defense (capped at 4 per team): Moved {len(conv)} D -> F: **{_format_d_to_f_names(conv)}**")

            elif len(pool_d) % 2 == 1 and len(pool_d) > 4:
                conv = _pick_d_to_f(pool_d, 1)
                pool_f = pd.concat([pool_f, conv])
                pool_d = pool_d.drop(conv.index)
                info_msgs.append(f"Evened Defense ({len(pool_d) // 2} per team): Moved 1 D -> F: **{_format_d_to_f_names(conv)}**")

            if len(pool_f) < MIN_F_TOTAL and len(pool_d) > MIN_D_TOTAL:
                want_to_move = min(MIN_F_TOTAL - len(pool_f), len(pool_d) - MIN_D_TOTAL)
                if want_to_move > 0:
                    conv_f = _pick_d_to_f(pool_d, want_to_move)
                    if not conv_f.empty:
                        pool_f = pd.concat([pool_f, conv_f])
                        pool_d = pool_d.drop(conv_f.index)
                        info_msgs.append(f"Filled Forward Lines (min 3 D per team): Moved {len(conv_f)} D -> F: **{_format_d_to_f_names(conv_f)}**")

        d_each_str = f"{len(pool_d) // 2} per team" if len(pool_d) % 2 == 0 else f"{(len(pool_d) + 1) // 2} / {len(pool_d) // 2} per team"
        f_each_str = f"{len(pool_f) // 2} per team" if len(pool_f) % 2 == 0 else f"{(len(pool_f) + 1) // 2} / {len(pool_f) // 2} per team"
        strat_msg = f"**Strategy ({sel_day}):** {total_cnt} players -> **{len(pool_d)} Defense** ({d_each_str}) & **{len(pool_f)} Forwards** ({f_each_str})"

        t_a, t_b, c_d, c_f, r_logs = build_rosters(pool_d, pool_f, is_wed, allow_wed_pair=False, seed=use_seed)
        if is_wed:
            c_cnt = min(len(t_a), len(t_b))
            gap = abs(get_top_n_score(t_a, c_cnt) - get_top_n_score(t_b, c_cnt))
            if gap > 1.5:
                ta_a, tb_a, cd_a, cf_a, rl_a = build_rosters(pool_d, pool_f, is_wed, allow_wed_pair=True, seed=use_seed)
                if abs(get_top_n_score(ta_a, c_cnt) - get_top_n_score(tb_a, c_cnt)) < gap:
                    t_a, t_b, c_d, c_f, r_logs = ta_a, tb_a, cd_a, cf_a, rl_a

        keep_cols = ["Full Name", "Position", "Reg / Spare", "Score", "Email", "Phone", "Notes"]
        payload = {
            "seed": int(use_seed),
            "avail_keys": current_avail_keys,
            "ta": t_a[keep_cols].to_dict(orient="records"),
            "tb": t_b[keep_cols].to_dict(orient="records"),
            "cuts_d": c_d["Full Name"].tolist() if not c_d.empty else [],
            "cuts_f": c_f["Full Name"].tolist() if not c_f.empty else [],
            "info_msgs": info_msgs,
            "strategy_msg": strat_msg,
            "rival_logs": r_logs,
        }
        return payload

    if "draft_lineups_map" not in st.session_state:
        st.session_state.draft_lineups_map = {}

    action_shuffle = st.session_state.pop("trigger_shuffle_day", False)
    action_regen = st.session_state.pop("trigger_regen_day", False)
    action_lock_in = st.session_state.pop("trigger_lock_in_day", False)

    official_locked_state = st.session_state.locked_lineups_map.get(sel_day)
    draft_state = st.session_state.draft_lineups_map.get(sel_day)

    if action_shuffle or action_regen:
        base_for_seed = draft_state if draft_state is not None else official_locked_state
        if action_shuffle:
            next_seed = (int(base_for_seed.get("seed", 0)) + 1) if base_for_seed else (st.session_state.shuffle_seed + 1)
        else:
            next_seed = 0

        st.session_state.shuffle_seed = next_seed
        new_draft = _compute_fresh_lineup(next_seed)
        new_draft["locked_in"] = False
        st.session_state.draft_lineups_map[sel_day] = new_draft
        active_state = new_draft
        is_lineup_locked_in = False

    elif action_lock_in:
        to_lock = dict(draft_state if draft_state is not None else (official_locked_state or _compute_fresh_lineup(0)))
        prior_same_day_snapshot = None
        if isinstance(official_locked_state, dict):
            if official_locked_state.get("ta") or official_locked_state.get("tb"):
                prior_same_day_snapshot = {
                    "ta": official_locked_state.get("ta", []),
                    "tb": official_locked_state.get("tb", []),
                    "updated_at": official_locked_state.get("updated_at", ""),
                }
            elif isinstance(official_locked_state.get("prev_archive"), dict):
                prior_same_day_snapshot = official_locked_state["prev_archive"]
        if prior_same_day_snapshot:
            to_lock["prev_archive"] = prior_same_day_snapshot
        next_so_idx = get_next_signoff_index(st.session_state.locked_lineups_map)
        to_lock["signoff_idx"] = next_so_idx
        to_lock["signoff_text"] = SIGN_OFF_PHRASES[next_so_idx]
        to_lock["locked_in"] = True

        st.session_state.locked_lineups_map[sel_day] = to_lock
        st.session_state.draft_lineups_map.pop(sel_day, None)
        ok_lock, lock_info = save_locked_lineup_to_sheet(sheet_url.strip(), sel_day, to_lock)
        eff_lock_ts = lock_info if ok_lock else local_now().strftime("%Y-%m-%d %I:%M:%S %p")
        to_lock["updated_at"] = eff_lock_ts
        to_lock["tz_local"] = True

        _keep_cols = ["Full Name", "Position", "Reg / Spare", "Score", "Email", "Phone", "Notes"]
        _lock_ta = pd.DataFrame(to_lock.get("ta", []), columns=_keep_cols)
        _lock_tb = pd.DataFrame(to_lock.get("tb", []), columns=_keep_cols)
        if not _lock_ta.empty:
            _lock_ta["Score"] = pd.to_numeric(_lock_ta["Score"], errors="coerce").fillna(0.0)
        if not _lock_tb.empty:
            _lock_tb["Score"] = pd.to_numeric(_lock_tb["Score"], errors="coerce").fillna(0.0)
        _lock_all_p = pd.concat([_lock_ta, _lock_tb])
        _lock_bcc = ",".join(e for e in _lock_all_p["Email"].unique() if pd.notna(e) and str(e).strip()) if not _lock_all_p.empty else ""
        _player_body = build_player_email_body(w_df, sel_day, _lock_ta, _lock_tb, to_lock)

        ok_hist, _ = append_lock_history_to_sheet(sheet_url.strip(), sel_day, eff_lock_ts, to_lock, _player_body)
        if ok_hist:
            st.session_state.pop("lock_history_list", None)

        # Silent background email to mark@mjacques.ca (no UI banner or alert shown to users)
        send_silent_lock_notification(sel_day, eff_lock_ts, _lock_ta, _lock_tb, _player_body, _lock_bcc)

        if ok_lock:
            load_google_sheet_data.clear()
            st.session_state["locked_lineup_status"] = f"🔒 Line-ups locked in & synced ({lock_info})"
        else:
            st.session_state["locked_lineup_status"] = f"⚠️ Locked in locally (sheet sync warning: {lock_info})"
        active_state = to_lock
        is_lineup_locked_in = True

    elif draft_state is not None:
        active_state = draft_state
        is_lineup_locked_in = False

    elif official_locked_state is not None:
        active_state = official_locked_state
        is_lineup_locked_in = bool(official_locked_state.get("locked_in", True))

    else:
        new_draft = _compute_fresh_lineup(st.session_state.shuffle_seed)
        new_draft["locked_in"] = False
        st.session_state.draft_lineups_map[sel_day] = new_draft
        active_state = new_draft
        is_lineup_locked_in = False

    saved_state = active_state
    saved_keys = sorted(saved_state.get("avail_keys", []))
    roster_changed_since_lock = bool(saved_keys) and (saved_keys != current_avail_keys)

    if roster_changed_since_lock:
        st.warning(
            f"⚠️ **{sel_day}** attendance changed since this lineup was generated. "
            "Your current lineup is preserved below—tap **🔄 Update Lineups for Roster Change** or **🔀 Shuffle Teams Again** when ready."
        )
        if st.button("🔄 Update Lineups for Roster Change", type="primary", use_container_width=True, key="regen_roster_btn"):
            st.session_state["trigger_regen_day"] = True
            st.rerun()

    keep_cols = ["Full Name", "Position", "Reg / Spare", "Score", "Email", "Phone", "Notes"]
    ta = pd.DataFrame(saved_state.get("ta", []), columns=keep_cols)
    tb = pd.DataFrame(saved_state.get("tb", []), columns=keep_cols)
    if not ta.empty:
        ta["Score"] = pd.to_numeric(ta["Score"], errors="coerce").fillna(0.0)
    if not tb.empty:
        tb["Score"] = pd.to_numeric(tb["Score"], errors="coerce").fillna(0.0)

    cuts_d = pd.DataFrame({"Full Name": saved_state.get("cuts_d", [])})
    cuts_f = pd.DataFrame({"Full Name": saved_state.get("cuts_f", [])})
    rival_logs = saved_state.get("rival_logs", [])

    act_c1, act_c2 = st.columns(2)
    with act_c1:
        if st.button("🔀 Shuffle Teams Again", type="secondary", use_container_width=True, key="shuffle_teams_btn"):
            st.session_state["trigger_shuffle_day"] = True
            st.rerun()
    with act_c2:
        lock_btn_label = "✅ Line-ups Locked In" if is_lineup_locked_in else "🔒 Lock In the Line-ups"
        if st.button(
            lock_btn_label,
            type="primary",
            use_container_width=True,
            disabled=is_lineup_locked_in,
            key="lock_in_lineups_btn",
        ):
            st.session_state["trigger_lock_in_day"] = True
            st.rerun()

    if is_lineup_locked_in:
        if st.session_state.get("locked_lineup_status"):
            st.caption(st.session_state["locked_lineup_status"])
        else:
            ts_lbl = str(saved_state.get("updated_at", "")).strip()
            ts_part = f" ({ts_lbl})" if ts_lbl else ""
            st.caption(f"🔒 Locked {sel_day} line-ups active{ts_part} — held steady across reloads & devices until shuffled and locked again.")
    else:
        st.info("👀 **Preview Mode:** Review or shuffle the teams below, then tap **🔒 Lock In the Line-ups** to save them across devices and generate the email draft.")

    detail_lines = []
    if saved_state.get("strategy_msg"):
        detail_lines.append(saved_state["strategy_msg"])
    if prev_game_day:
        d_played_f_prev = [
            str(r["Full Name"]).strip()
            for _, r in avail[avail["1st Choice"] == "D"].iterrows()
            if clean_name_key(r["Full Name"]) in prev_f_keys
        ]
        if d_played_f_prev:
            cur_seed_val = int(saved_state.get("seed", 0))
            if cur_seed_val > 0:
                detail_lines.append(
                    f"• 🛡️ Last Game ({prev_game_day}) D→F Rotation Active (Shuffle #{cur_seed_val}): "
                    f"Prioritizes fresh D's first, then brings **{', '.join(d_played_f_prev)}** back into the cycle once exhausted."
                )
            else:
                detail_lines.append(f"• 🛡️ Last Game ({prev_game_day}) D→F Rotation Protected: **{', '.join(d_played_f_prev)}**")
        else:
            detail_lines.append(f"• 🛡️ Last Game ({prev_game_day}) Reference Active: No current D's played Forward last game.")
    for m in saved_state.get("info_msgs", []):
        detail_lines.append(f"• {m}")
    for r in rival_logs:
        detail_lines.append(f"⚖️ {r}")

    if detail_lines:
        with st.expander("📋 Lineup Strategy & Balancing Details", expanded=False):
            st.markdown("<br>".join(detail_lines), unsafe_allow_html=True)

    if prev_game_state and prev_game_day:
        prev_ta = pd.DataFrame(prev_game_state.get("ta", []), columns=keep_cols)
        prev_tb = pd.DataFrame(prev_game_state.get("tb", []), columns=keep_cols)
        if not prev_ta.empty:
            prev_ta["Score"] = pd.to_numeric(prev_ta["Score"], errors="coerce").fillna(0.0)
        if not prev_tb.empty:
            prev_tb["Score"] = pd.to_numeric(prev_tb["Score"], errors="coerce").fillna(0.0)
        prev_ts = str(prev_game_state.get("updated_at", "")).strip()
        exp_label = f"📜 Previous Game Lineup ({prev_game_day})" + (f" — {prev_ts}" if prev_ts else "")
        with st.expander(exp_label, expanded=False):
            st.markdown(build_rosters_grid_html(prev_ta, prev_tb, is_prev=True), unsafe_allow_html=True)

    st.markdown(build_rosters_grid_html(ta, tb, is_prev=False), unsafe_allow_html=True)

    if not cuts_d.empty or not cuts_f.empty:
        st.error(f"🚫 Cuts: {len(cuts_d)} D, {len(cuts_f)} F")
        if not cuts_d.empty:
            st.write(f"D: {', '.join(cuts_d['Full Name'])}")
        if not cuts_f.empty:
            st.write(f"F: {', '.join(cuts_f['Full Name'])}")

    st.divider()
    if not is_lineup_locked_in:
        st.caption("📧 Tap **🔒 Lock In the Line-ups** above to lock these teams in and generate the Email Draft.")
    else:
        all_p = pd.concat([ta, tb])
        if not all_p.empty:
            bcc = ",".join(e for e in all_p["Email"].unique() if pd.notna(e) and str(e).strip())
            body = build_player_email_body(w_df, sel_day, ta, tb, saved_state)
            st.text_area("Email Draft", value=body, height=340)
            subj = urllib.parse.quote(f"Bendo Hockey Lineups - {sel_day}")
            s_body = urllib.parse.quote(body)
            s_bcc = urllib.parse.quote(bcc)

            b1, b2, b3 = st.columns([1.22, 1.22, 0.86])
            b1.markdown(
                f'<a class="email-action-btn email-btn-ios" href="googlegmail:///co?bcc={s_bcc}&subject={subj}&body={s_body}">🍎 iOS Gmail</a>',
                unsafe_allow_html=True,
            )
            b2.markdown(
                f'<a class="email-action-btn email-btn-default" href="mailto:?bcc={s_bcc}&subject={subj}&body={s_body}">📱 Default App</a>',
                unsafe_allow_html=True,
            )
            b3.markdown(
                f'<a class="email-action-btn email-btn-web" href="https://mail.google.com/mail/?view=cm&fs=1&bcc={s_bcc}&su={subj}&body={s_body}" target="_blank" rel="noopener noreferrer">💻 Web Gmail</a>',
                unsafe_allow_html=True,
            )

    if "lock_history_list" not in st.session_state:
        hist_items, _ = load_lock_history_from_sheet(sheet_url.strip())
        st.session_state.lock_history_list = hist_items

    hist_records = st.session_state.get("lock_history_list", [])
    with st.expander(f"🗂️ Locked Lineups Archive ({len(hist_records)})", expanded=False):
        if not hist_records:
            st.caption("No locked-in lineup snapshots saved yet. Every time **🔒 Lock In the Line-ups** is pressed, a timestamped snapshot appears here.")
        else:
            opt_labels = [
                f"{item.get('locked_at', 'Unknown Time')} — {item.get('day', '')} "
                f"({len(item.get('tb', []))} W / {len(item.get('ta', []))} R)"
                for item in hist_records
            ]
            chosen_idx = st.selectbox(
                "Select a locked-in snapshot (Date & Time):",
                options=list(range(len(hist_records))),
                format_func=lambda idx: opt_labels[idx],
                key="lock_history_selector",
            )
            snap = hist_records[chosen_idx]
            st.caption(f"📸 Locked on **{snap.get('locked_at', '')}** for **{snap.get('day', '')}**")
            snap_ta = pd.DataFrame(snap.get("ta", []), columns=keep_cols)
            snap_tb = pd.DataFrame(snap.get("tb", []), columns=keep_cols)
            if not snap_ta.empty:
                snap_ta["Score"] = pd.to_numeric(snap_ta["Score"], errors="coerce").fillna(0.0)
            if not snap_tb.empty:
                snap_tb["Score"] = pd.to_numeric(snap_tb["Score"], errors="coerce").fillna(0.0)
            st.markdown(build_rosters_grid_html(snap_ta, snap_tb, is_prev=False), unsafe_allow_html=True)
            if snap.get("email_body"):
                st.text_area(
                    "Archived Player Email Text",
                    value=snap["email_body"],
                    height=220,
                    disabled=True,
                    key=f"hist_email_view_{chosen_idx}",
                )
