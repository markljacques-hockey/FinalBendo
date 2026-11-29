import streamlit as st
import pandas as pd
import urllib.parse
import urllib.request
import io
import re
import json
import random
from datetime import datetime, timedelta

try:
    import gspread
    from google.oauth2.service_account import Credentials
    HAS_GSPREAD = True
except ImportError:
    HAS_GSPREAD = False

st.set_page_config(page_title="Hockey Team Balancer", layout="wide")

# Mobile-first CSS for green navigation buttons, side-by-side SMS day buttons (Yellow & Red),
# and side-by-side player counts on iPhone & desktop
st.markdown(
    """
    <style>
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

    /* Force top navigation buttons & game-day button rows to stay side-by-side on iPhone */
    div[data-testid="stHorizontalBlock"]:has(.st-key-nav_btn_summary),
    div[data-testid="stHorizontalBlock"]:has(.st-key-sms_day_btn_0),
    div[data-testid="stHorizontalBlock"]:has(.st-key-gen_day_btn_0) {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        gap: 8px !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.st-key-nav_btn_summary) > div[data-testid="stColumn"],
    div[data-testid="stHorizontalBlock"]:has(.st-key-sms_day_btn_0) > div[data-testid="stColumn"],
    div[data-testid="stHorizontalBlock"]:has(.st-key-gen_day_btn_0) > div[data-testid="stColumn"] {
        flex: 1 1 0 !important;
        min-width: 0 !important;
        width: auto !important;
    }

    /* Nav Button 1: Weekly Availability Summary = EMERALD GREEN */
    .st-key-nav_btn_summary button[kind="primary"] {
        background-color: #16a34a !important;
        color: #ffffff !important;
        border: 3px solid #86efac !important;
        box-shadow: 0 3px 10px rgba(22, 163, 74, 0.38) !important;
    }
    .st-key-nav_btn_summary button[kind="secondary"] {
        background-color: rgba(22, 163, 74, 0.36) !important;
        color: #ffffff !important;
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
        color: #ffffff !important;
        border: 3px solid #93c5fd !important;
        box-shadow: 0 3px 10px rgba(37, 99, 235, 0.38) !important;
    }
    .st-key-nav_btn_lineups button[kind="secondary"] {
        background-color: rgba(37, 99, 235, 0.36) !important;
        color: #ffffff !important;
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
        color: #111827 !important;
        border: 3px solid #fef08a !important;
        box-shadow: 0 3px 10px rgba(250, 204, 21, 0.40) !important;
    }
    .st-key-sms_day_btn_0 button[kind="secondary"],
    .st-key-gen_day_btn_0 button[kind="secondary"] {
        background-color: rgba(250, 204, 21, 0.38) !important;
        color: #ffffff !important;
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
        color: #ffffff !important;
        border: 3px solid #fca5a5 !important;
        box-shadow: 0 3px 10px rgba(220, 38, 38, 0.40) !important;
    }
    .st-key-sms_day_btn_1 button[kind="secondary"],
    .st-key-gen_day_btn_1 button[kind="secondary"] {
        background-color: rgba(220, 38, 38, 0.38) !important;
        color: #ffffff !important;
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
        color: #ffffff !important;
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
        gap: 6px;
        width: 100%;
        margin: 4px 0 8px 0;
        align-items: stretch;
    }
    .team-card {
        flex: 1 1 0;
        min-width: 0;
        border-radius: 10px;
        padding: 6px 6px 5px 6px;
        border: 1px solid rgba(148, 163, 184, 0.35);
        background-color: rgba(15, 23, 42, 0.35);
    }
    .team-card-red {
        border-top: 3px solid #ef4444;
    }
    .team-card-white {
        border-top: 3px solid #e2e8f0;
    }
    .team-card-title {
        font-size: 1.02rem;
        font-weight: 800;
        line-height: 1.15;
        margin: 0 0 3px 0;
    }
    .team-card-meta {
        font-size: 0.72rem;
        line-height: 1.22;
        margin-bottom: 4px;
        opacity: 0.95;
    }
    .roster-table {
        width: 100%;
        border-collapse: collapse;
        table-layout: fixed;
    }
    .roster-table th {
        font-size: 0.68rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.02em;
        opacity: 0.75;
        padding: 2px 4px;
        border-bottom: 1px solid rgba(148, 163, 184, 0.35);
        text-align: left;
    }
    .roster-table th.pos-col,
    .roster-table td.pos-col {
        width: 24px;
        text-align: center;
        padding-left: 2px;
        padding-right: 2px;
    }
    .roster-table td {
        font-size: 0.78rem;
        font-weight: 600;
        line-height: 1.12;
        padding: 2.5px 4px;
        border-bottom: 1px solid rgba(148, 163, 184, 0.16);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .roster-table tr.spare-row td {
        background-color: #EFEFEF !important;
        color: #222222 !important;
    }

    /* Long-press / tap-to-call directory list in Quick Text expander */
    .call-dir-list {
        display: flex;
        flex-direction: column;
        gap: 6px;
        margin: 8px 0 12px 0;
    }
    .call-dir-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 8px 12px;
        border-radius: 8px;
        border: 1px solid rgba(148, 163, 184, 0.28);
        background-color: rgba(15, 23, 42, 0.25);
        font-size: 0.95rem;
    }
    .call-dir-row.spare-item {
        background-color: #EFEFEF;
        color: #222222;
    }
    .call-dir-name {
        font-weight: 700;
    }
    .call-dir-link {
        font-weight: 800;
        color: #38bdf8 !important;
        text-decoration: underline !important;
        -webkit-touch-callout: default !important;
    }
    .call-dir-row.spare-item .call-dir-link {
        color: #0369a1 !important;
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


def get_gspread_client():
    if not HAS_GSPREAD:
        return None, "gspread library not installed."
    if "gcp_service_account" not in st.secrets:
        return None, "gcp_service_account not found in Streamlit Secrets."
    try:
        raw_secret = st.secrets["gcp_service_account"]
        if isinstance(raw_secret, str):
            creds_dict = json.loads(raw_secret)
        else:
            creds_dict = dict(raw_secret)
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_info(
            creds_dict, scopes=scopes
        )
        client = gspread.authorize(creds)
        return client, None
    except Exception as e:
        return None, f"Service account auth error: {e}"


@st.cache_data(ttl=60)
def load_google_sheet_data(sheet_url):
    try:
        m = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", sheet_url)
        if not m:
            return None, "Invalid Google Sheets URL."
        sid = m.group(1)
        url = (
            f"https://docs.google.com/spreadsheets/d/{sid}"
            "/export?format=xlsx"
        )
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        data = pd.read_excel(
            io.BytesIO(raw), sheet_name=None, header=1
        )
        return data, None
    except Exception as e:
        msg = (
            f"Could not read Google Sheet ({e}). Ensure Share access "
            "is set to 'Anyone with the link can view'."
        )
        return None, msg


def save_changes_to_google_sheet(sheet_url, summary_df, valid_sheets):
    client, err = get_gspread_client()
    if err:
        return False, err

    m = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", sheet_url)
    if not m:
        return False, "Invalid Google Sheets URL."
    sid = m.group(1)

    try:
        spreadsheet = client.open_by_key(sid)
        sheet_title = spreadsheet.title
        summary_map = {}
        for _, r in summary_df.iterrows():
            summary_map[r["Key"]] = r

        updated_tabs = []
        checked_info = []
        for day in valid_sheets:
            try:
                ws = spreadsheet.worksheet(day)
            except Exception:
                continue

            all_vals = ws.get_all_values()
            if len(all_vals) < 2:
                continue

            # Auto-detect header row (usually row 2 / index 1, or row 1 / index 0)
            hdr_idx = None
            norm_h = []
            for candidate_r in range(min(5, len(all_vals))):
                test_h = [
                    "".join(str(h).lower().split())
                    for h in all_vals[candidate_r]
                ]
                if "availability" in test_h or "avail" in test_h:
                    hdr_idx = candidate_r
                    norm_h = test_h
                    break

            if hdr_idx is None:
                continue

            def find_idx(targets):
                for t in targets:
                    if t in norm_h:
                        return norm_h.index(t)
                return None

            idx_avail = find_idx(["availability", "avail"])
            idx_name = find_idx(["name", "fullname"])
            idx_first = find_idx(["first_name", "firstname"])
            idx_last = find_idx(["last_name", "lastname"])
            idx_1st = find_idx(["1stchoice", "position"])
            idx_2nd = find_idx(["2ndchoice"])
            idx_score = find_idx(["score", "rating", "skill"])
            idx_reg = find_idx(["reg/spare", "status"])
            idx_notes = find_idx(["notes", "note"])
            idx_phone = find_idx(["phone", "phonenumber", "cell", "mobile"])

            if idx_avail is None:
                continue

            cells_to_update = []
            matched_rows = 0
            for r_idx in range(hdr_idx + 1, len(all_vals)):
                row_vals = all_vals[r_idx]
                keys_to_try = []

                if idx_name is not None and idx_name < len(row_vals):
                    nm_val = str(row_vals[idx_name]).strip()
                    if nm_val:
                        keys_to_try.append(clean_name_key(nm_val))

                if idx_first is not None and idx_last is not None:
                    fp = (
                        str(row_vals[idx_first]).strip()
                        if idx_first < len(row_vals)
                        else ""
                    )
                    lp = (
                        str(row_vals[idx_last]).strip()
                        if idx_last < len(row_vals)
                        else ""
                    )
                    combo = f"{fp} {lp}".strip()
                    if combo:
                        keys_to_try.append(clean_name_key(combo))

                matched_key = next(
                    (k for k in keys_to_try if k in summary_map), None
                )
                if not matched_key:
                    continue

                matched_rows += 1
                s_row = summary_map[matched_key]
                sheet_row_num = r_idx + 1

                new_avail = "Y" if bool(s_row[day]) else "N"
                cur_avail = (
                    str(row_vals[idx_avail]).strip().upper()
                    if idx_avail < len(row_vals)
                    else ""
                )
                cur_bool = cur_avail.startswith("Y")
                if bool(s_row[day]) != cur_bool:
                    cells_to_update.append(
                        gspread.Cell(
                            sheet_row_num, idx_avail + 1, new_avail
                        )
                    )

                field_pairs = [
                    (idx_1st, str(s_row["1st Choice"]).strip()),
                    (idx_2nd, str(s_row["2nd Choice"]).strip()),
                    (idx_reg, str(s_row["Reg / Spare"]).strip()),
                    (idx_notes, str(s_row["Notes"]).strip()),
                    (idx_phone, str(s_row["Phone"]).strip()),
                ]
                for c_idx, new_v in field_pairs:
                    if c_idx is not None:
                        old_v = (
                            str(row_vals[c_idx]).strip()
                            if c_idx < len(row_vals)
                            else ""
                        )
                        if new_v != old_v:
                            cells_to_update.append(
                                gspread.Cell(
                                    sheet_row_num, c_idx + 1, new_v
                                )
                            )

                if idx_score is not None:
                    new_sc = float(s_row["Score"])
                    old_raw = (
                        str(row_vals[idx_score]).strip()
                        if idx_score < len(row_vals)
                        else ""
                    )
                    try:
                        old_sc = float(old_raw) if old_raw else 0.0
                    except ValueError:
                        old_sc = -1.0
                    if abs(new_sc - old_sc) > 0.01:
                        cells_to_update.append(
                            gspread.Cell(
                                sheet_row_num, idx_score + 1, new_sc
                            )
                        )

            checked_info.append(f"{day}: {matched_rows} rows")
            if cells_to_update:
                ws.update_cells(
                    cells_to_update, value_input_option="USER_ENTERED"
                )
                updated_tabs.append(
                    f"{day} ({len(cells_to_update)} cells)"
                )

        if updated_tabs:
            return (
                True,
                f"Saved to '{sheet_title}': {', '.join(updated_tabs)}",
            )
        detail = ", ".join(checked_info) if checked_info else "no matching tabs"
        return (
            True,
            f"No differences found in '{sheet_title}' (checked {detail}).",
        )
    except Exception as e:
        return False, f"Error saving to Google Sheet: {e}"


def score_aware_snake_draft(
    players, pre_a_list=None, pre_b_list=None, seed=0
):
    pre_a_list = pre_a_list or []
    pre_b_list = pre_b_list or []
    pre_a = len(pre_a_list)
    pre_b = len(pre_b_list)
    rng = random.Random(seed)

    # Sort by Score descending, breaking ties randomly via seed
    if not players.empty:
        shuffled = players.sample(frac=1, random_state=seed).reset_index(
            drop=True
        )
        players = shuffled.sort_values(
            by="Score", ascending=False, kind="mergesort"
        ).reset_index(drop=True)
    else:
        players = players.reset_index(drop=True)

    mirror = pre_b > pre_a
    start = pre_a + pre_b
    list_a, list_b = [], []

    # Pairwise randomized snake draft:
    # Pair players in skill tiers (0-1, 2-3, 4-5...) and randomly assign
    # who gets the higher vs lower pick in each tier when seed > 0 so
    # repeated shuffles produce genuinely varied, well-balanced lineups.
    idx = 0
    n_p = len(players)
    while idx < n_p:
        if idx + 1 < n_p:
            slot = start + idx
            default_a_first = (slot % 4 == 0) or (slot % 4 == 3)
            if mirror:
                default_a_first = not default_a_first
            a_gets_first = (
                rng.choice([True, False]) if seed > 0 else default_a_first
            )
            if a_gets_first:
                list_a.append(players.iloc[idx])
                list_b.append(players.iloc[idx + 1])
            else:
                list_b.append(players.iloc[idx])
                list_a.append(players.iloc[idx + 1])
            idx += 2
        else:
            # Odd leftover player goes to whichever team currently has fewer at this position
            tot_a = pre_a + len(list_a)
            tot_b = pre_b + len(list_b)
            if tot_a < tot_b:
                list_a.append(players.iloc[idx])
            elif tot_b < tot_a:
                list_b.append(players.iloc[idx])
            else:
                if rng.choice([True, False]) if seed > 0 else True:
                    list_a.append(players.iloc[idx])
                else:
                    list_b.append(players.iloc[idx])
            idx += 1

    # Score-aware swap optimization within this position
    # (only swaps drafted players, keeping pre-assigned rivals locked)
    pre_scores_a = [float(p["Score"]) for p in pre_a_list]
    pre_scores_b = [float(p["Score"]) for p in pre_b_list]
    n_compare = min(
        len(pre_scores_a) + len(list_a), len(pre_scores_b) + len(list_b)
    )

    def pos_gap(la, lb):
        sa_all = sorted(
            pre_scores_a + [float(r["Score"]) for r in la], reverse=True
        )
        sb_all = sorted(
            pre_scores_b + [float(r["Score"]) for r in lb], reverse=True
        )
        return abs(sum(sa_all[:n_compare]) - sum(sb_all[:n_compare]))

    improved = True
    while improved and list_a and list_b and n_compare > 0:
        improved = False
        cur_diff = pos_gap(list_a, list_b)
        if cur_diff <= 0.01:
            break

        best_diff = cur_diff
        candidates = []
        for idx_a in range(len(list_a)):
            for idx_b in range(len(list_b)):
                list_a[idx_a], list_b[idx_b] = list_b[idx_b], list_a[idx_a]
                new_diff = pos_gap(list_a, list_b)
                list_a[idx_a], list_b[idx_b] = list_b[idx_b], list_a[idx_a]
                if new_diff + 1e-6 < best_diff:
                    best_diff = new_diff
                    candidates = [(idx_a, idx_b)]
                elif abs(new_diff - best_diff) <= 1e-6 and best_diff + 1e-6 < cur_diff:
                    candidates.append((idx_a, idx_b))

        if candidates:
            ia, ib = rng.choice(candidates) if seed > 0 else candidates[0]
            list_a[ia], list_b[ib] = list_b[ib], list_a[ia]
            improved = True

    cols = players.columns
    df_a = (
        pd.DataFrame(list_a, columns=cols)
        if list_a
        else pd.DataFrame(columns=cols)
    )
    df_b = (
        pd.DataFrame(list_b, columns=cols)
        if list_b
        else pd.DataFrame(columns=cols)
    )
    return df_a, df_b


def format_team_list(df, team_name):
    if df.empty:
        return f"{team_name} (0 players):\n"
    txt = f"{team_name} ({len(df)} players):\n"
    if "Position" in df.columns and "Full Name" in df.columns:
        s_df = df.sort_values(
            by=["Position", "Full Name"], ascending=[True, True]
        )
        for _, row in s_df.iterrows():
            txt += f"- {row['Full Name']} ({row['Position']})\n"
    return txt


def get_top_n_score(df, n):
    if df.empty or n <= 0:
        return 0
    return df.sort_values(by="Score", ascending=False).head(n)[
        "Score"
    ].sum()


def clean_name_key(name):
    if pd.isna(name):
        return ""
    return str(name).lower().replace(" ", "").strip()


def get_first_name(full_name):
    if pd.isna(full_name):
        return ""
    parts = str(full_name).strip().split()
    return parts[0] if parts else ""


def build_invite_sms_text(first_name, game_day):
    return (
        f"Hi {first_name}. Are you available to play {game_day} at WFCU "
        f"at 8:50 a.m.? Let me know ASAP please so I know if I have to "
        f"get anyone else. I may have reached out to various people to "
        f"fill the open spot(s) and the position(s) will be filled as "
        f"people get back to me. Thanks"
    )


def format_sms_link(phone_val, body_text=""):
    if pd.isna(phone_val):
        return ""
    raw = str(phone_val).strip()
    if not raw or raw.lower() == "nan":
        return ""
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    if len(digits) == 10:
        sms_num = f"+1{digits}"
    elif len(digits) == 11 and digits.startswith("1"):
        sms_num = f"+{digits}"
    else:
        sms_num = f"+{digits}"
    if body_text:
        enc_body = urllib.parse.quote(body_text)
        return f"sms:{sms_num}?&body={enc_body}"
    return f"sms:{sms_num}"


def format_tel_link(phone_val):
    if pd.isna(phone_val):
        return ""
    raw = str(phone_val).strip()
    if not raw or raw.lower() == "nan":
        return ""
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    if len(digits) == 10:
        return f"tel:+1{digits}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"tel:+{digits}"
    return f"tel:+{digits}"


def format_phone_display(phone_val):
    if pd.isna(phone_val):
        return ""
    raw = str(phone_val).strip()
    if not raw or raw.lower() == "nan":
        return ""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    return raw


def style_spare_rows(df, disp_cols):
    if df.empty or "Reg / Spare" not in df.columns:
        return df[disp_cols]
    is_spare = (
        df["Reg / Spare"].fillna("").astype(str).str.strip().str.upper()
        == "S"
    )

    def highlight(row):
        if is_spare.loc[row.name]:
            return ["background-color: #EFEFEF; color: #333333"] * len(
                row
            )
        return [""] * len(row)

    return df[disp_cols].style.apply(highlight, axis=1)


def build_compact_team_card_html(
    df,
    title,
    card_class,
    tot_score,
    def_score,
    fwd_score,
    da_n,
    fa_n,
    show_top_overall=False,
    c_cnt=0,
    fair_score=0.0,
    top_pos_parts=None,
):
    meta_lines = [
        f"<strong>Total:</strong> {tot_score:.1f} &bull; "
        f"<strong>D:</strong> {def_score:.1f} | <strong>F:</strong> {fwd_score:.1f}"
    ]
    if show_top_overall:
        meta_lines.append(f"<strong>Top {c_cnt}:</strong> {fair_score:.1f}")
    if top_pos_parts:
        meta_lines.append(" | ".join(top_pos_parts))
    meta_lines.append(f"Players: {len(df)} ({da_n} D / {fa_n} F)")

    rows_html = ""
    for _, r in df.iterrows():
        is_s = (
            str(r.get("Reg / Spare", "")).strip().upper() == "S"
        )
        tr_cls = ' class="spare-row"' if is_s else ""
        nm = str(r.get("Full Name", "")).strip()
        pos = str(r.get("Position", "")).strip()
        rows_html += (
            f"<tr{tr_cls}>"
            f"<td>{nm}</td>"
            f'<td class="pos-col">{pos}</td>'
            f"</tr>"
        )

    return (
        f'<div class="team-card {card_class}">'
        f'<div class="team-card-title">{title}</div>'
        f'<div class="team-card-meta">{"<br>".join(meta_lines)}</div>'
        f'<table class="roster-table">'
        f"<thead><tr><th>Player</th><th class=\"pos-col\">Pos</th></tr></thead>"
        f"<tbody>{rows_html}</tbody>"
        f"</table>"
        f"</div>"
    )


def find_col(df, names):
    if isinstance(names, str):
        names = [names]
    targets = ["".join(t.lower().split()) for t in names]
    for col in df.columns:
        if "".join(str(col).lower().split()) in targets:
            return col
    return None


def extract_clean_sheet_df(raw_df, is_master=False):
    df = raw_df.copy()
    c_name = find_col(df, ["name", "full name", "fullname"])
    c_first = find_col(df, ["first_name", "first name", "firstname"])
    c_last = find_col(df, ["last_name", "last name", "lastname"])

    if c_name:
        df["Full Name"] = (
            df[c_name].fillna("").astype(str).str.strip()
        )
        if c_first and c_last:
            fp = df[c_first].fillna("").astype(str).str.strip()
            lp = df[c_last].fillna("").astype(str).str.strip()
            fb = (fp + " " + lp).str.strip()
            df["Full Name"] = df["Full Name"].where(
                df["Full Name"] != "", fb
            )
    elif c_first and c_last:
        fp = df[c_first].fillna("").astype(str).str.strip()
        lp = df[c_last].fillna("").astype(str).str.strip()
        df["Full Name"] = (fp + " " + lp).str.strip()
    else:
        df["Full Name"] = ""

    df = df[df["Full Name"] != ""].copy()
    df["Key"] = df["Full Name"].apply(clean_name_key)

    c_avail = find_col(df, ["availability", "avail"])
    c_1st = find_col(df, ["1st choice", "1stchoice", "position"])
    c_2nd = find_col(df, ["2nd choice", "2ndchoice"])
    c_score = find_col(df, ["score", "rating", "skill"])
    c_email = find_col(df, ["email", "e-mail"])
    c_reg = find_col(df, ["reg / spare", "reg/spare", "status"])
    c_notes = find_col(df, ["notes", "note"])
    c_phone = find_col(df, ["phone", "phone number", "cell", "mobile"])
    c_days = find_col(df, ["days", "day"])
    c_bday = find_col(df, ["b-day", "bday", "birthday", "dob"])

    df["Availability"] = (
        df[c_avail].fillna("").astype(str).str.strip().str.upper()
        if c_avail
        else "N"
    )
    df["1st Choice"] = (
        df[c_1st].fillna("").astype(str).str.strip().str.upper()
        if c_1st
        else ""
    )
    df["2nd Choice"] = (
        df[c_2nd].fillna("").astype(str).str.strip().str.upper()
        if c_2nd
        else ""
    )
    df["Score"] = (
        pd.to_numeric(df[c_score], errors="coerce").fillna(0.0)
        if c_score
        else 0.0
    )
    df["Email"] = (
        df[c_email].fillna("").astype(str).str.strip()
        if c_email
        else ""
    )
    df["Reg / Spare"] = (
        df[c_reg].fillna("S").astype(str).str.strip().str.upper()
        if c_reg
        else "S"
    )
    df["Notes"] = (
        df[c_notes].fillna("").astype(str).str.strip()
        if c_notes
        else ""
    )
    df["Phone"] = (
        df[c_phone].fillna("").astype(str).str.strip()
        if c_phone
        else ""
    )

    if c_days:
        df["Days"] = (
            df[c_days].fillna("").astype(str).str.strip().str.upper()
        )
    elif is_master and len(df.columns) > 1:
        col_b = df.columns[1]
        df["Days"] = (
            df[col_b].fillna("").astype(str).str.strip().str.upper()
        )
    else:
        df["Days"] = ""

    df["B-day"] = (
        pd.to_datetime(df[c_bday], errors="coerce")
        if c_bday
        else pd.NaT
    )
    return df


def build_summary_table(all_sheets, valid_sheets, master_name):
    players = {}

    if master_name and master_name in all_sheets:
        df_m = extract_clean_sheet_df(
            all_sheets[master_name], is_master=True
        )
        for _, r in df_m.iterrows():
            k = r["Key"]
            if k not in players:
                reg = (
                    r["Reg / Spare"]
                    if r["Reg / Spare"] in ["R", "S", "IR"]
                    else "S"
                )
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

    for day in valid_sheets:
        df_d = extract_clean_sheet_df(
            all_sheets[day], is_master=False
        )
        for _, r in df_d.iterrows():
            k = r["Key"]
            avail = r["Availability"].startswith("Y")
            if k not in players:
                reg = (
                    r["Reg / Spare"]
                    if r["Reg / Spare"] in ["R", "S", "IR"]
                    else "S"
                )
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
                cols = [
                    "Days",
                    "1st Choice",
                    "2nd Choice",
                    "Email",
                    "Phone",
                    "Notes",
                ]
                for c in cols:
                    if not players[k][c] and r[c]:
                        players[k][c] = r[c]
                if players[k]["Score"] == 0 and r["Score"] > 0:
                    players[k]["Score"] = float(r["Score"])
            players[k][day] = avail

    out = pd.DataFrame(list(players.values()))
    if not out.empty:
        out["Sort_R"] = out["Reg / Spare"].apply(
            lambda x: 0 if x == "R" else (1 if x == "S" else 2)
        )
        out = (
            out.sort_values(by=["Sort_R", "Full Name"])
            .drop(columns=["Sort_R"])
            .reset_index(drop=True)
        )
    return out


def get_birthday_message(players_df, bday_col="B-day"):
    if not bday_col or bday_col not in players_df.columns:
        return "", []

    today = datetime.now()
    if today.weekday() == 6:
        s_wk = today + timedelta(days=1)
    else:
        s_wk = today - timedelta(days=today.weekday())

    s_wk = s_wk.replace(hour=0, minute=0, second=0, microsecond=0)
    e_wk = (s_wk + timedelta(days=6)).replace(
        hour=23, minute=59, second=59, microsecond=999999
    )

    celebrants = []
    w_df = players_df.copy()
    w_df[bday_col] = pd.to_datetime(w_df[bday_col], errors="coerce")

    for _, row in w_df.iterrows():
        bday = row[bday_col]
        if pd.isna(bday):
            continue
        try:
            cands = []
            for y in [today.year, today.year - 1, today.year + 1]:
                try:
                    cands.append(bday.replace(year=y))
                except ValueError:
                    cands.append(
                        bday.replace(year=y, month=3, day=1)
                    )
            if any(s_wk <= c <= e_wk for c in cands):
                raw_n = row.get("Full Name", row.get("Name", ""))
                nm = str(raw_n).strip()
                if nm and nm.lower() != "nan" and nm not in celebrants:
                    celebrants.append(nm)
        except Exception:
            continue

    if not celebrants:
        return "", []

    if len(celebrants) > 2:
        head = ", ".join(celebrants[:-1])
        names_str = f"{head} and {celebrants[-1]}"
    else:
        names_str = " and ".join(celebrants)

    verb = "is" if len(celebrants) == 1 else "are"
    noun = "birthday" if len(celebrants) == 1 else "birthdays"
    msg = (
        f"🎉 Congratulations to {names_str} who {verb} "
        f"celebrating their {noun} this week!\n\n"
    )
    return msg, celebrants


def build_rosters(pool_d, pool_f, is_wed, allow_wed_pair=False, seed=0):
    pd_w = pool_d.copy()
    pf_w = pool_f.copy()
    pre_a, pre_b, logs = [], [], []
    TARGET_D = 8
    MAX_P = 30
    rng = random.Random(seed)

    def extract(nm, pd_p, pf_p):
        k = clean_name_key(nm)
        pd_p["K"] = pd_p["Full Name"].apply(clean_name_key)
        pf_p["K"] = pf_p["Full Name"].apply(clean_name_key)
        md = pd_p[pd_p["K"] == k]
        mf = pf_p[pf_p["K"] == k]
        if not md.empty:
            r = md.iloc[0].copy()
            r["Assigned_Pos"] = "D"
            return r, pd_p.drop(md.index), pf_p
        if not mf.empty:
            r = mf.iloc[0].copy()
            r["Assigned_Pos"] = "F"
            return r, pd_p, pf_p.drop(mf.index)
        return None, pd_p, pf_p

    def put_back(obj, pd_p, pf_p):
        if obj is not None:
            if obj["Assigned_Pos"] == "D":
                pd_p = pd.concat([pd_p, obj.to_frame().T])
            else:
                pf_p = pd.concat([pf_p, obj.to_frame().T])
        return pd_p, pf_p

    rivals = [
        ("Mark Hicks", "Gary Fera"),
    ]
    pidx = 0
    for p1, p2 in rivals:
        o1, pd_w, pf_w = extract(p1, pd_w, pf_w)
        o2, pd_w, pf_w = extract(p2, pd_w, pf_w)

        if o1 is not None and o2 is not None:
            pset = {clean_name_key(p1), clean_name_key(p2)}
            hf = {
                clean_name_key("Mark Hicks"),
                clean_name_key("Gary Fera"),
            }
            gkey = clean_name_key("Gary Fera")
            g_obj = (
                o1 if clean_name_key(o1["Full Name"]) == gkey else o2
            )

            if (
                is_wed
                and pset == hf
                and g_obj["Assigned_Pos"] == "D"
                and allow_wed_pair
            ):
                pd_w, pf_w = put_back(o1, pd_w, pf_w)
                pd_w, pf_w = put_back(o2, pd_w, pf_w)
                logs.append(
                    "Wednesday Exception: Allowed Mark Hicks & Gary "
                    "Fera (on Defence) into open draft for balance"
                )
            else:
                srt = sorted(
                    [o1, o2], key=lambda x: x["Score"], reverse=True
                )
                flip_team = rng.choice([True, False]) if seed > 0 else (pidx % 2 == 1)
                if not flip_team:
                    pre_a.append(srt[0])
                    pre_b.append(srt[1])
                else:
                    pre_b.append(srt[0])
                    pre_a.append(srt[1])
                logs.append(f"Separated {p1} & {p2}")
                pidx += 1
        else:
            pd_w, pf_w = put_back(o1, pd_w, pf_w)
            pd_w, pf_w = put_back(o2, pd_w, pf_w)

    for df_x in [pd_w, pf_w]:
        if "K" in df_x.columns:
            del df_x["K"]

    pd_w = pd_w.sort_values(
        by=["Status_Rank", "Score"],
        ascending=[True, False],
        kind="mergesort",
    )
    pf_w = pf_w.sort_values(
        by=["Status_Rank", "Score"],
        ascending=[True, False],
        kind="mergesort",
    )

    pre_da = len([p for p in pre_a if p["Assigned_Pos"] == "D"])
    pre_db = len([p for p in pre_b if p["Assigned_Pos"] == "D"])
    pre_fa = len([p for p in pre_a if p["Assigned_Pos"] == "F"])
    pre_fb = len([p for p in pre_b if p["Assigned_Pos"] == "F"])

    tot_pre_d = pre_da + pre_db
    tot_pre_f = pre_fa + pre_fb

    rem_d = max(0, min(TARGET_D, len(pd_w) + tot_pre_d) - tot_pre_d)
    sel_d = pd_w.head(rem_d).copy()
    cuts_d = pd_w.iloc[len(sel_d):].copy()

    max_f = MAX_P - (len(sel_d) + tot_pre_d)
    rem_f = max(0, max_f - tot_pre_f)
    sel_f = pf_w.head(rem_f).copy()
    cuts_f = pf_w.iloc[len(sel_f):].copy()

    sel_d["Position"] = "D"
    sel_f["Position"] = "F"
    for p in pre_a + pre_b:
        p["Position"] = p["Assigned_Pos"]

    pre_d_a = [p for p in pre_a if p["Assigned_Pos"] == "D"]
    pre_d_b = [p for p in pre_b if p["Assigned_Pos"] == "D"]
    pre_f_a = [p for p in pre_a if p["Assigned_Pos"] == "F"]
    pre_f_b = [p for p in pre_b if p["Assigned_Pos"] == "F"]

    da, db = score_aware_snake_draft(sel_d, pre_d_a, pre_d_b, seed=seed)
    fa, fb = score_aware_snake_draft(
        sel_f, pre_f_a, pre_f_b, seed=(seed * 31 + 7 if seed > 0 else 0)
    )

    # If Defense has a residual score skew, allow same-position Forward swaps
    # to offset the overall team score gap while keeping Forward scores tight
    def_all_a = sorted(
        [float(p["Score"]) for p in pre_d_a]
        + [float(x) for x in da["Score"]],
        reverse=True,
    )
    def_all_b = sorted(
        [float(p["Score"]) for p in pre_d_b]
        + [float(x) for x in db["Score"]],
        reverse=True,
    )
    min_d_cnt = min(len(def_all_a), len(def_all_b))
    def_skew = sum(def_all_a[:min_d_cnt]) - sum(def_all_b[:min_d_cnt])

    if abs(def_skew) > 0.01 and not fa.empty and not fb.empty:
        fa_list = [fa.iloc[i] for i in range(len(fa))]
        fb_list = [fb.iloc[i] for i in range(len(fb))]
        pre_f_sa = [float(p["Score"]) for p in pre_f_a]
        pre_f_sb = [float(p["Score"]) for p in pre_f_b]
        min_f_cnt = min(
            len(pre_f_sa) + len(fa_list), len(pre_f_sb) + len(fb_list)
        )

        def fwd_combo_loss(la, lb):
            sa = sorted(
                pre_f_sa + [float(r["Score"]) for r in la], reverse=True
            )
            sb = sorted(
                pre_f_sb + [float(r["Score"]) for r in lb], reverse=True
            )
            fwd_diff = sum(sa[:min_f_cnt]) - sum(sb[:min_f_cnt])
            total_gap = abs(def_skew + fwd_diff)
            return total_gap + 0.35 * abs(fwd_diff)

        swapped = True
        while swapped and min_f_cnt > 0:
            swapped = False
            best_loss = fwd_combo_loss(fa_list, fb_list)
            best_cands = []
            for ia in range(len(fa_list)):
                for ib in range(len(fb_list)):
                    fa_list[ia], fb_list[ib] = fb_list[ib], fa_list[ia]
                    cand_loss = fwd_combo_loss(fa_list, fb_list)
                    fa_list[ia], fb_list[ib] = fb_list[ib], fa_list[ia]
                    if cand_loss + 1e-6 < best_loss:
                        best_loss = cand_loss
                        best_cands = [(ia, ib)]
                    elif (
                        abs(cand_loss - best_loss) <= 1e-6
                        and best_loss + 1e-6 < fwd_combo_loss(fa_list, fb_list)
                    ):
                        best_cands.append((ia, ib))
            if best_cands:
                ia, ib = (
                    rng.choice(best_cands) if seed > 0 else best_cands[0]
                )
                fa_list[ia], fb_list[ib] = fb_list[ib], fa_list[ia]
                swapped = True

        fa = pd.DataFrame(fa_list, columns=sel_f.columns)
        fb = pd.DataFrame(fb_list, columns=sel_f.columns)

    cols = [
        "Full Name",
        "Position",
        "Reg / Spare",
        "Score",
        "Email",
        "Phone",
        "Notes",
    ]

    def to_df(lst):
        return (
            pd.DataFrame(lst)
            if lst
            else pd.DataFrame(columns=cols)
        )

    ta = pd.concat([to_df(pre_a), da, fa], ignore_index=True)
    tb = pd.concat([to_df(pre_b), db, fb], ignore_index=True)
    ta = ta.sort_values(by=["Position", "Full Name"]).reset_index(
        drop=True
    )
    tb = tb.sort_values(by=["Position", "Full Name"]).reset_index(
        drop=True
    )
    return ta, tb, cuts_d, cuts_f, logs


# --- MAIN APP ---
st.title("🏒 Hockey Team Generator")

col_url, col_ref = st.columns([4, 1])
with col_url:
    sheet_url = st.text_input(
        "Google Sheets Link:",
        value=DEFAULT_GOOGLE_SHEET_URL,
        placeholder="https://docs.google.com/spreadsheets/d/...",
    )
with col_ref:
    st.write("")
    st.write("")
    if st.button("🔄 Refresh Sheet", type="secondary", use_container_width=True):
        load_google_sheet_data.clear()
        if "summary_df" in st.session_state:
            del st.session_state["summary_df"]
        st.rerun()

if "YOUR_SHEET_ID_HERE" in sheet_url or not sheet_url.strip():
    st.info(
        "Paste your Google Sheets URL above (or save it permanently "
        "in `DEFAULT_GOOGLE_SHEET_URL` inside `hockey_app.py`)."
    )
    st.stop()

all_sheets, error_msg = load_google_sheet_data(sheet_url.strip())
sig = f"gsheet_{sheet_url.strip()}"

if error_msg:
    st.error(f"❌ {error_msg}")
    st.stop()

if all_sheets is not None:
    names = list(all_sheets.keys())
    master_name = next(
        (s for s in names if "master" in s.lower()), None
    )
    blocked = [
        "master", "instructions", "instruction", "reference", "setup"
    ]
    valid_sheets = [
        s
        for s in names
        if not any(b in s.strip().lower() for b in blocked)
    ]

    if not valid_sheets:
        st.error("No valid game sheets found.")
        st.stop()

    if (
        st.session_state.get("sig") != sig
        or "summary_df" not in st.session_state
    ):
        st.session_state.summary_df = build_summary_table(
            all_sheets, valid_sheets, master_name
        )
        st.session_state.sig = sig

    # True Green Navigation Buttons (solid green when selected, bright text on translucent green when inactive)
    nav_c1, nav_c2 = st.columns(2)
    with nav_c1:
        is_sum = st.session_state.active_view == "summary"
        if st.button(
            "📋 Weekly Availability Summary",
            type="primary" if is_sum else "secondary",
            use_container_width=True,
            key="nav_btn_summary",
        ):
            st.session_state.active_view = "summary"
            st.rerun()
    with nav_c2:
        is_gen = st.session_state.active_view == "lineups"
        if st.button(
            "🏒 Generate Day Lineups",
            type="primary" if is_gen else "secondary",
            use_container_width=True,
            key="nav_btn_lineups",
        ):
            st.session_state.active_view = "lineups"
            st.rerun()

    st.divider()

    if st.session_state.active_view == "summary":
        st.subheader("Master Roster & Game-Day Availability")
        st.write(
            "Check or uncheck who is playing on each day below. "
            "Tap any phone number to text, or use the quick text launcher below."
        )

        # Render game-day counters side-by-side even on narrow iPhone viewports
        cards_html = '<div class="day-metrics-row">'
        for day in valid_sheets:
            cnt = int(st.session_state.summary_df[day].sum())
            cards_html += (
                f'<div class="day-metric-card">'
                f'<div class="day-metric-label">{day} Players In</div>'
                f'<div class="day-metric-value">{cnt}</div>'
                f"</div>"
            )
        cards_html += "</div>"
        st.markdown(cards_html, unsafe_allow_html=True)

        # Read selected SMS day from session state (defaults to first valid sheet)
        sms_day = st.session_state.get("sms_target_day", valid_sheets[0])
        if sms_day not in valid_sheets:
            sms_day = valid_sheets[0]
            st.session_state["sms_target_day"] = sms_day

        # Build clickable SMS link column with personalized pre-filled invite
        def make_row_sms(row):
            fn = get_first_name(row["Full Name"])
            msg = build_invite_sms_text(fn, sms_day)
            return format_sms_link(row["Phone"], msg)

        st.session_state.summary_df["SMS_Link"] = (
            st.session_state.summary_df.apply(make_row_sms, axis=1)
        )

        disp_cols = (
            ["Full Name", "Reg / Spare", "Days"]
            + valid_sheets
            + ["SMS_Link", "1st Choice", "2nd Choice", "Score", "Notes"]
        )

        cfg = {
            "Full Name": st.column_config.TextColumn(
                "Player Name", disabled=True
            ),
            "Reg / Spare": st.column_config.SelectboxColumn(
                "Reg / Spare", options=["R", "S", "IR"], width="small"
            ),
            "Days": st.column_config.SelectboxColumn(
                "Days",
                help="M = Monday, MW = Mon & Wed, W = Wednesday",
                options=["M", "MW", "W", ""],
                width="small",
            ),
            "SMS_Link": st.column_config.LinkColumn(
                "Phone (Tap to Text)",
                help="Tap to open SMS / Messages with pre-filled game invite",
                display_text=r"sms:\+?1?(\d{7,15})",
                disabled=True,
            ),
            "1st Choice": st.column_config.SelectboxColumn(
                "1st Choice", options=["F", "D", ""], width="small"
            ),
            "2nd Choice": st.column_config.SelectboxColumn(
                "2nd Choice",
                options=["F", "D", "G", ""],
                width="small",
            ),
            "Score": st.column_config.NumberColumn(
                "Score",
                min_value=0.0,
                max_value=10.0,
                step=0.5,
                width="small",
            ),
            "Notes": st.column_config.TextColumn("Notes"),
        }
        for day in valid_sheets:
            cfg[day] = st.column_config.CheckboxColumn(
                day, default=False, width="small"
            )

        styled_summary = style_spare_rows(
            st.session_state.summary_df, disp_cols
        )
        h_sum = (len(st.session_state.summary_df) + 1) * 35 + 3
        edited = st.data_editor(
            styled_summary,
            column_config=cfg,
            hide_index=True,
            use_container_width=True,
            height=h_sum,
            key="attendance_editor",
        )

        editable_cols = [c for c in disp_cols if c != "SMS_Link"]
        for col in editable_cols:
            st.session_state.summary_df[col] = edited[col]

        if st.button(
            "💾 Save Changes to Google Sheet",
            type="primary",
            use_container_width=True,
        ):
            with st.spinner("Saving to Google Sheets..."):
                ok, msg = save_changes_to_google_sheet(
                    sheet_url.strip(),
                    st.session_state.summary_df,
                    valid_sheets,
                )
            if ok:
                load_google_sheet_data.clear()
                st.success(f"✅ {msg}")
            else:
                st.error(f"❌ {msg}")

        st.markdown("**Game Day for SMS Text Invite:**")
        sms_btn_cols = st.columns(len(valid_sheets))
        for idx, day_opt in enumerate(valid_sheets):
            with sms_btn_cols[idx]:
                is_sel = sms_day == day_opt
                btn_lbl = f"✅ {day_opt}" if is_sel else day_opt
                if st.button(
                    btn_lbl,
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                    key=f"sms_day_btn_{idx}",
                ):
                    st.session_state["sms_target_day"] = day_opt
                    st.rerun()

        with st.expander("📱 Quick Text / Call / Edit Phone Numbers", expanded=False):
            phone_players = st.session_state.summary_df[
                st.session_state.summary_df["SMS_Link"] != ""
            ].copy()
            if not phone_players.empty:
                p_options = {}
                for _, pr in phone_players.iterrows():
                    disp_p = format_phone_display(pr["Phone"])
                    lbl = f"{pr['Full Name']} ({pr['Reg / Spare']}) — {disp_p}"
                    p_options[lbl] = (pr["Full Name"], pr["Phone"])

                sel_p_lbl = st.selectbox(
                    "Select Player to Text or Call:",
                    list(p_options.keys()),
                    key="quick_sms_player",
                )
                target_nm, target_phone = p_options[sel_p_lbl]
                default_invite = build_invite_sms_text(
                    get_first_name(target_nm), sms_day
                )
                sms_txt = st.text_area(
                    "Message Preview (editable):",
                    value=default_invite,
                    height=90,
                    key=f"quick_sms_body_{clean_name_key(target_nm)}_{sms_day}",
                )
                full_sms_url = format_sms_link(
                    target_phone, sms_txt.strip()
                )
                full_tel_url = format_tel_link(target_phone)

                act_c1, act_c2 = st.columns(2)
                with act_c1:
                    st.link_button(
                        f"💬 Text {target_nm}",
                        full_sms_url,
                        use_container_width=True,
                    )
                with act_c2:
                    if full_tel_url:
                        st.link_button(
                            f"📞 Call {target_nm}",
                            full_tel_url,
                            use_container_width=True,
                        )

                st.markdown(
                    "**Tap or Long-Press Any Number to Call:**"
                )
                dir_html = '<div class="call-dir-list">'
                for _, pr in phone_players.iterrows():
                    tel_href = format_tel_link(pr["Phone"])
                    disp_p = format_phone_display(pr["Phone"])
                    if not tel_href:
                        continue
                    is_sp = (
                        str(pr.get("Reg / Spare", "")).strip().upper()
                        == "S"
                    )
                    row_cls = (
                        "call-dir-row spare-item"
                        if is_sp
                        else "call-dir-row"
                    )
                    dir_html += (
                        f'<div class="{row_cls}">'
                        f'<span class="call-dir-name">{pr["Full Name"]} ({pr["Reg / Spare"]})</span>'
                        f'<a class="call-dir-link" href="{tel_href}">{disp_p}</a>'
                        f"</div>"
                    )
                dir_html += "</div>"
                st.markdown(dir_html, unsafe_allow_html=True)

            st.caption("Edit raw phone numbers below if needed (click Save Changes above to sync):")
            phone_edit_df = st.data_editor(
                st.session_state.summary_df[["Full Name", "Phone"]],
                column_config={
                    "Full Name": st.column_config.TextColumn("Player Name", disabled=True),
                    "Phone": st.column_config.TextColumn("Phone Number"),
                },
                hide_index=True,
                use_container_width=True,
                key="phone_number_editor",
            )
            st.session_state.summary_df["Phone"] = phone_edit_df["Phone"]

    else:
        sel_day = st.session_state.get("gen_target_day", valid_sheets[0])
        if sel_day not in valid_sheets:
            sel_day = valid_sheets[0]
            st.session_state["gen_target_day"] = sel_day

        st.markdown("**Select Game Day to Generate Lineups:**")
        gen_btn_cols = st.columns(len(valid_sheets))
        for idx, day_opt in enumerate(valid_sheets):
            with gen_btn_cols[idx]:
                is_sel = sel_day == day_opt
                btn_lbl = f"✅ {day_opt}" if is_sel else day_opt
                if st.button(
                    btn_lbl,
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                    key=f"gen_day_btn_{idx}",
                ):
                    st.session_state["gen_target_day"] = day_opt
                    st.rerun()
        is_mon = "monday" in sel_day.strip().lower()
        is_wed = "wednesday" in sel_day.strip().lower()
        seed = st.session_state.shuffle_seed

        w_df = st.session_state.summary_df.copy()
        w_df["1st Choice"] = (
            w_df["1st Choice"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.upper()
        )
        w_df["2nd Choice"] = (
            w_df["2nd Choice"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.upper()
        )
        w_df["Reg / Spare"] = (
            w_df["Reg / Spare"]
            .fillna("S")
            .astype(str)
            .str.strip()
            .str.upper()
        )
        w_df["Score"] = pd.to_numeric(
            w_df["Score"], errors="coerce"
        ).fillna(0.0)

        if is_wed:
            g_mask = (
                w_df["Full Name"].apply(clean_name_key)
                == clean_name_key("Gary Fera")
            )
            if g_mask.any():
                w_df.loc[g_mask, "1st Choice"] = "D"
                w_df.loc[g_mask, "2nd Choice"] = "F"

        avail = w_df[w_df[sel_day] == True].copy()
        if avail.empty:
            st.warning(
                f"No players checked in for **{sel_day}**. "
                "Use **Weekly Availability Summary** first."
            )
            st.stop()

        total = len(avail)
        TARGET_D = 8

        miss = avail[~avail["1st Choice"].isin(["F", "D"])]
        if not miss.empty:
            m_names = ", ".join(miss["Full Name"])
            st.warning(
                f"⚠️ Missing 1st Choice for: **{m_names}** "
                "(assigned as Forward; edit in Summary)."
            )

        bday_msg, bday_names = get_birthday_message(w_df, "B-day")
        with st.expander("🎂 Birthday Debugger", expanded=True):
            today = datetime.now()
            s_wk = (
                today + timedelta(days=1)
                if today.weekday() == 6
                else today - timedelta(days=today.weekday())
            )
            e_wk = s_wk + timedelta(days=6)
            st.write(
                f"**Scanning Window:** {s_wk.strftime('%a %b %d')}"
                f" — {e_wk.strftime('%a %b %d')}"
            )
            if bday_names:
                st.success(
                    f"**Birthdays Found:** {', '.join(bday_names)}"
                )
            else:
                st.info("No birthdays found this week.")
            st.caption(f"Checked {len(w_df)} players in roster.")

        n_series = avail["Notes"].fillna("").astype(str).str.strip()
        noted = avail[n_series != ""]
        if not noted.empty:
            lbl = f"📝 Active Player Notes ({len(noted)})"
            with st.expander(lbl, expanded=False):
                for _, nr in noted.iterrows():
                    st.write(
                        f"- **{nr['Full Name']}**: {nr['Notes']}"
                    )

        avail = avail.sample(
            frac=1, random_state=seed
        ).reset_index(drop=True)
        avail["Status_Rank"] = avail["Reg / Spare"].apply(
            lambda x: 0 if x == "R" else (1 if x == "S" else 2)
        )
        avail = avail.sort_values(
            by=["Status_Rank", "Score"],
            ascending=[True, False],
            kind="mergesort",
        )

        pool_d = avail[avail["1st Choice"] == "D"].copy()
        pool_f = avail[avail["1st Choice"] == "F"].copy()
        pool_oth = avail[
            ~avail["1st Choice"].isin(["D", "F"])
        ].copy()
        if not pool_oth.empty:
            pool_f = pd.concat([pool_f, pool_oth])

        MIN_D_TOTAL = 6
        MIN_F_TOTAL = 12
        moved_f_to_d = False

        def sort_2nd_choice_cands(df_cands, protect_gary=False):
            c = df_cands.copy()
            if c.empty:
                return c
            if seed > 0:
                c = c.sample(frac=1, random_state=seed)
                if protect_gary:
                    c["Is_Gary"] = (
                        c["Full Name"].apply(clean_name_key)
                        == clean_name_key("Gary Fera")
                    )
                    c = c.sort_values(
                        by=["Is_Gary", "Status_Rank"],
                        ascending=[True, True],
                        kind="mergesort",
                    ).drop(columns=["Is_Gary"])
                else:
                    c = c.sort_values(
                        by=["Status_Rank"],
                        ascending=[True],
                        kind="mergesort",
                    )
            else:
                if protect_gary:
                    c["Is_Gary"] = (
                        c["Full Name"].apply(clean_name_key)
                        == clean_name_key("Gary Fera")
                    )
                    c = c.sort_values(
                        by=["Is_Gary", "Status_Rank", "Score"],
                        ascending=[True, True, False],
                        kind="mergesort",
                    ).drop(columns=["Is_Gary"])
            return c

        # 1. Promote F -> D ONLY if genuinely short on Defense AND enough Forwards remain
        if len(pool_d) < TARGET_D:
            if len(pool_d) < MIN_D_TOTAL:
                needed_min = MIN_D_TOTAL - len(pool_d)
                extra_above_min = max(
                    0,
                    min(
                        TARGET_D - MIN_D_TOTAL,
                        len(pool_f) - needed_min - MIN_F_TOTAL,
                    ),
                )
                needed = needed_min + extra_above_min
            else:
                needed = min(
                    TARGET_D - len(pool_d),
                    max(0, len(pool_f) - MIN_F_TOTAL),
                )

            if needed > 0:
                cands = sort_2nd_choice_cands(
                    pool_f[pool_f["2nd Choice"] == "D"],
                    protect_gary=is_mon,
                )
                if not cands.empty:
                    conv = cands.head(needed)
                    pool_d = pd.concat([pool_d, conv])
                    pool_f = pool_f.drop(conv.index)
                    moved_f_to_d = True
                    mv = ", ".join(conv["Full Name"])
                    st.info(
                        f"Balanced Defense: Moved "
                        f"{len(conv)} F -> D: **{mv}**"
                    )

        # 2. Move D -> F ONLY if no F -> D promotion occurred on this lineup
        if not moved_f_to_d:
            if len(pool_d) > TARGET_D:
                excess = len(pool_d) - TARGET_D
                c_2nd = sort_2nd_choice_cands(
                    pool_d[pool_d["2nd Choice"] == "F"],
                    protect_gary=False,
                )
                if len(c_2nd) >= excess:
                    conv = c_2nd.head(excess)
                else:
                    rem = excess - len(c_2nd)
                    oth = pool_d.drop(c_2nd.index).copy()
                    conv = pd.concat([c_2nd, oth.tail(rem)])
                pool_f = pd.concat([pool_f, conv])
                pool_d = pool_d.drop(conv.index)
                mv = ", ".join(conv["Full Name"])
                st.info(
                    f"Balanced Defense (capped at 4 per team): Moved "
                    f"{len(conv)} D -> F: **{mv}**"
                )

            elif len(pool_d) % 2 == 1 and len(pool_d) > 4:
                c_2nd = sort_2nd_choice_cands(
                    pool_d[pool_d["2nd Choice"] == "F"],
                    protect_gary=False,
                )
                if not c_2nd.empty:
                    conv = c_2nd.head(1)
                else:
                    oth = pool_d.copy()
                    conv = oth.tail(1)
                pool_f = pd.concat([pool_f, conv])
                pool_d = pool_d.drop(conv.index)
                mv = ", ".join(conv["Full Name"])
                d_each = len(pool_d) // 2
                st.info(
                    f"Evened Defense ({d_each} per team): Moved "
                    f"1 D -> F: **{mv}**"
                )

            # Ensure at least 2 Forward lines per team (12 Forwards total) when possible,
            # without ever dropping below 3 Defensemen per team (6 Defensemen total)
            if len(pool_f) < MIN_F_TOTAL and len(pool_d) > MIN_D_TOTAL:
                f_shortfall = MIN_F_TOTAL - len(pool_f)
                max_d_to_move = len(pool_d) - MIN_D_TOTAL
                want_to_move = min(f_shortfall, max_d_to_move)

                c_2nd_f = sort_2nd_choice_cands(
                    pool_d[pool_d["2nd Choice"] == "F"],
                    protect_gary=False,
                )
                if not c_2nd_f.empty and want_to_move > 0:
                    conv_f = c_2nd_f.head(want_to_move)
                    pool_f = pd.concat([pool_f, conv_f])
                    pool_d = pool_d.drop(conv_f.index)
                    mv = ", ".join(conv_f["Full Name"])
                    st.info(
                        f"Filled Forward Lines (min 3 D per team): Moved "
                        f"{len(conv_f)} D -> F: **{mv}**"
                    )

        d_each_str = (
            f"{len(pool_d) // 2} per team"
            if len(pool_d) % 2 == 0
            else f"{(len(pool_d) + 1) // 2} / {len(pool_d) // 2} per team"
        )
        f_each_str = (
            f"{len(pool_f) // 2} per team"
            if len(pool_f) % 2 == 0
            else f"{(len(pool_f) + 1) // 2} / {len(pool_f) // 2} per team"
        )
        st.info(
            f"**Strategy ({sel_day}):** {total} players -> "
            f"**{len(pool_d)} Defense** ({d_each_str}) & "
            f"**{len(pool_f)} Forwards** ({f_each_str})"
        )

        ta, tb, cuts_d, cuts_f, rival_logs = build_rosters(
            pool_d, pool_f, is_wed, allow_wed_pair=False, seed=seed
        )

        if is_wed:
            c_cnt = min(len(ta), len(tb))
            gap = abs(
                get_top_n_score(ta, c_cnt)
                - get_top_n_score(tb, c_cnt)
            )
            if gap > 1.5:
                alt = build_rosters(
                    pool_d,
                    pool_f,
                    is_wed,
                    allow_wed_pair=True,
                    seed=seed,
                )
                ta_a, tb_a, cd_a, cf_a, rl_a = alt
                a_gap = abs(
                    get_top_n_score(ta_a, c_cnt)
                    - get_top_n_score(tb_a, c_cnt)
                )
                if a_gap < gap:
                    ta, tb = ta_a, tb_a
                    cuts_d, cuts_f = cd_a, cf_a
                    rival_logs = rl_a

        if st.button(
            "🔀 Shuffle Teams Again",
            type="secondary",
            use_container_width=True,
            key="shuffle_teams_btn",
        ):
            st.session_state.shuffle_seed += 1
            st.rerun()

        if rival_logs:
            st.divider()
            for r in rival_logs:
                st.success(f"⚖️ {r}")

        c_cnt = min(len(ta), len(tb))
        tot_a = ta["Score"].sum()
        tot_b = tb["Score"].sum()
        fair_a = get_top_n_score(ta, c_cnt)
        fair_b = get_top_n_score(tb, c_cnt)

        ta_d = ta[ta["Position"] == "D"]
        ta_f = ta[ta["Position"] == "F"]
        tb_d = tb[tb["Position"] == "D"]
        tb_f = tb[tb["Position"] == "F"]

        da_n, fa_n = len(ta_d), len(ta_f)
        db_n, fb_n = len(tb_d), len(tb_f)

        def_a = ta_d["Score"].sum()
        fwd_a = ta_f["Score"].sum()
        def_b = tb_d["Score"].sum()
        fwd_b = tb_f["Score"].sum()

        min_d = min(da_n, db_n)
        min_f = min(fa_n, fb_n)
        top_def_a = get_top_n_score(ta_d, min_d)
        top_def_b = get_top_n_score(tb_d, min_d)
        top_fwd_a = get_top_n_score(ta_f, min_f)
        top_fwd_b = get_top_n_score(tb_f, min_f)

        top_pos_a = []
        if da_n != db_n:
            top_pos_a.append(f"<strong>Top {min_d} D:</strong> {top_def_a:.1f}")
        if fa_n != fb_n:
            top_pos_a.append(f"<strong>Top {min_f} F:</strong> {top_fwd_a:.1f}")

        top_pos_b = []
        if da_n != db_n:
            top_pos_b.append(f"<strong>Top {min_d} D:</strong> {top_def_b:.1f}")
        if fa_n != fb_n:
            top_pos_b.append(f"<strong>Top {min_f} F:</strong> {top_fwd_b:.1f}")

        red_card_html = build_compact_team_card_html(
            ta,
            "🔴 Red Team",
            "team-card-red",
            tot_a,
            def_a,
            fwd_a,
            da_n,
            fa_n,
            show_top_overall=(len(ta) != len(tb)),
            c_cnt=c_cnt,
            fair_score=fair_a,
            top_pos_parts=top_pos_a,
        )
        white_card_html = build_compact_team_card_html(
            tb,
            "⚪ White Team",
            "team-card-white",
            tot_b,
            def_b,
            fwd_b,
            db_n,
            fb_n,
            show_top_overall=(len(ta) != len(tb)),
            c_cnt=c_cnt,
            fair_score=fair_b,
            top_pos_parts=top_pos_b,
        )
        st.markdown(
            f'<div class="rosters-grid">{red_card_html}{white_card_html}</div>',
            unsafe_allow_html=True,
        )

        if not cuts_d.empty or not cuts_f.empty:
            st.error(f"🚫 Cuts: {len(cuts_d)} D, {len(cuts_f)} F")
            if not cuts_d.empty:
                st.write(f"D: {', '.join(cuts_d['Full Name'])}")
            if not cuts_f.empty:
                st.write(f"F: {', '.join(cuts_f['Full Name'])}")

        st.divider()
        all_p = pd.concat([ta, tb])
        if not all_p.empty:
            recips = [
                e
                for e in all_p["Email"].unique()
                if pd.notna(e) and str(e).strip()
            ]
            bcc = ",".join(recips)
            r_txt = format_team_list(ta, "RED TEAM")
            w_txt = format_team_list(tb, "WHITE TEAM")
            body = (
                f"{bday_msg}Hello everyone,\n\n"
                f"Here are the rosters for the upcoming game:\n\n"
                f"{r_txt}\n"
                f"{w_txt}\n"
                f"Keep your sticks on the ice!"
            )

            st.text_area("Email Draft", value=body, height=300)
            subj = urllib.parse.quote(
                f"Bendo Hockey Lineups - {sel_day}"
            )
            s_body = urllib.parse.quote(body)
            s_bcc = urllib.parse.quote(bcc)

            b1, b2, b3 = st.columns(3)
            b1.link_button(
                "📱 Default App",
                f"mailto:?bcc={s_bcc}&subject={subj}&body={s_body}",
            )
            b2.link_button(
                "💻 Gmail Web",
                f"https://mail.google.com/mail/?view=cm&fs=1"
                f"&bcc={s_bcc}&su={subj}&body={s_body}",
            )
            b3.link_button(
                "🍎 iOS Gmail",
                f"googlegmail:///co?bcc={s_bcc}"
                f"&subject={subj}&body={s_body}",
            )
