"""Three themes: 'Grid' (default, acid-green pixel-mosaic look), 'Night' (Magicroll's near-black site) and 'Paper' (the Quest brief's cream cards).

Data colours follow one rule: attention is DIVERGING around 50 (the point where hazard = h0).
Red = viewers leaking, grey = neutral, blue = holding. Never red-vs-green (colour-blind safe).
"""

THEMES = {
    "Notis": {  # soft glassmorphism: cream/lavender wash, frosted cards, pill controls, ink text
        "bg": "#f1ede6", "panel": "#ffffff", "panel2": "#f6f2fb", "border": "#ffffffcc",
        "text": "#1b1b1f", "muted": "#6f6b78", "accent": "#7c5cf0", "accent2": "#f2a98c",
        "low": "#e8704f", "mid": "#e6e0d6", "high": "#6b57d6", "series_before": "#e8704f",
        "series_after": "#6b57d6", "good": "#3f8f5a", "warn": "#d99a1c", "bad": "#d4503a",
        "grid": "#e9e3f2", "plot_bg": "rgba(255,255,255,0.55)", "template": "plotly_white",
        "sheet": "#ffffff", "sheet_text": "#1b1b1f", "sheet_accent": "#7c5cf0", "on": "#ffffff", "sharp": False, "soft": True,
    },
    "Grid": {  # acid-green / black / warm-grey: pixel-mosaic, blocky, condensed caps
        "bg": "#0b0e0b", "panel": "#121712", "panel2": "#1a221a", "border": "#2b372b",
        "text": "#ecefe6", "muted": "#8d9a8a", "accent": "#3be012", "accent2": "#1f6b26",
        "low": "#ff5d3a", "mid": "#2a332a", "high": "#3be012", "series_before": "#ff5d3a",
        "series_after": "#3be012", "good": "#3be012", "warn": "#f4c542", "bad": "#ff5d3a",
        "grid": "#1d261d", "plot_bg": "#121712", "template": "plotly_dark",
        "sheet": "#d6d4ca", "sheet_text": "#0b0e0b", "sheet_accent": "#1f6b26", "on": "#0b0e0b", "sharp": True, "soft": False,
    },
    "Night": {
        "bg": "#0a0a0c", "panel": "#141418", "panel2": "#1b1b21", "border": "#2a2a33",
        "text": "#efefef", "muted": "#9c9c9c", "accent": "#a78bfa", "accent2": "#f472b6",
        "low": "#eb6263", "mid": "#383838", "high": "#338ced", "series_before": "#e76624",
        "series_after": "#338ced", "good": "#0aac23", "warn": "#fbb315", "bad": "#dc3c3d",
        "grid": "#26262c", "plot_bg": "#141418", "template": "plotly_dark",
        "sheet": "#141418", "sheet_text": "#efefef", "sheet_accent": "#a78bfa", "on": "#ffffff", "sharp": False, "soft": False,
    },
    "Paper": {
        "bg": "#f7f3ea", "panel": "#ffffff", "panel2": "#fbf8f1", "border": "#e8e1d3",
        "text": "#191919", "muted": "#666666", "accent": "#3451d1", "accent2": "#e5603b",
        "low": "#ec4647", "mid": "#efefef", "high": "#257de0", "series_before": "#f47230",
        "series_after": "#257de0", "good": "#008a17", "warn": "#f2a600", "bad": "#dc3c3d",
        "grid": "#eee8dc", "plot_bg": "#ffffff", "template": "plotly_white",
        "sheet": "#ffffff", "sheet_text": "#191919", "sheet_accent": "#3451d1", "on": "#ffffff", "sharp": False, "soft": False,
    },
}


def attention_colorscale(t: dict):
    """0 -> red, 50 -> neutral grey, 100 -> blue."""
    return [[0.0, t["low"]], [0.5, t["mid"]], [1.0, t["high"]]]


def sharp_css(t: dict) -> str:
    """Grid theme only: square corners, hard rules, condensed caps for headings, mono caps for labels, pixel-grid page."""
    if not t["sharp"]:
        return ""
    return f"""
[data-testid="stAppViewContainer"] {{ background-image: linear-gradient({t['grid']} 1px, transparent 1px), linear-gradient(90deg, {t['grid']} 1px, transparent 1px);
  background-size: 28px 28px; }}
h1, h2, h3, h4, .sp-display, .sp-kpi .val, [data-testid="stMetricValue"], .sp-sheet h1 {{ font-family: 'Barlow Condensed', 'Arial Narrow', sans-serif !important;
  text-transform: uppercase; font-weight: 800 !important; letter-spacing: 0; }}
h4 {{ font-size: 1.5rem !important; }}
.sp-kpi .lbl, .sp-ts, .sp-chip, .sp-level span, .stTabs [data-baseweb="tab"] p, div.stButton > button, div.stDownloadButton > button,
[data-testid="stWidgetLabel"] p, [data-testid="stCaptionContainer"] p {{ font-family: 'Space Mono', monospace !important; text-transform: uppercase; letter-spacing: .05em; font-size: .72rem !important; }}
.sp-kpi, .sp-card, .sp-win, .sp-disclaimer, .sp-demo, .sp-chip, .sp-ts, .sp-score, .sp-ev, .sp-level span, .sp-bar, .sp-bar > i,
.stTabs [data-baseweb="tab"], div.stButton > button, div.stDownloadButton > button, textarea, input, [data-testid="stExpander"],
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div, [data-testid="stFileUploaderDropzone"],
[data-testid="stAlertContainer"], [data-testid="stButtonGroup"] button {{ border-radius: 0 !important; }}
.sp-kpi {{ border-top: 4px solid var(--accent); }}
.sp-kpi:hover {{ transform: none; background: var(--panel2); }}
.sp-kpi .val {{ font-size: 3rem; }}
.sp-card {{ border-left: 4px solid var(--border); }}
.sp-drop {{ border-left: 6px solid var(--low); }}
.sp-win {{ background: {t['accent']}; color: {t['on']}; border: none; }}
.sp-win * {{ color: {t['on']} !important; }}
.sp-disclaimer {{ background: var(--panel); border: 1px solid {t['warn']}; border-left: 6px solid {t['warn']}; }}
.sp-score, .sp-step .n {{ color: {t['on']}; }}
.sp-step .n {{ border-radius: 0; }}
.sp-chip {{ background: transparent; }}
.sp-chip.acc {{ background: var(--accent); color: {t['on']}; border-color: var(--accent); }}
.stTabs [data-baseweb="tab-list"] {{ gap: 0; border-bottom: 2px solid var(--border); }}
.stTabs [data-baseweb="tab"] {{ border: none; border-right: 1px solid var(--border); background: var(--panel); }}
.stTabs [aria-selected="true"] {{ background: var(--accent) !important; }}
.stTabs [aria-selected="true"] p {{ color: {t['on']} !important; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}
div.stButton > button, div.stDownloadButton > button {{ border: 1px solid var(--text); background: transparent; }}
div.stButton > button:hover, div.stDownloadButton > button:hover {{ background: var(--accent); color: {t['on']}; border-color: var(--accent); transform: none; }}
div.stButton > button[kind="primary"] {{ background: var(--accent); color: {t['on']}; border: 1px solid var(--accent); }}
div.stButton > button[kind="primary"] p {{ color: {t['on']} !important; font-weight: 700; }}
div.stButton > button:hover p, div.stDownloadButton > button:hover p {{ color: {t['on']} !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] p, [data-testid="stButtonGroup"] button[kind*="Active"] p {{ color: {t['on']} !important; }}
[data-testid="stSidebar"] > div:first-child {{ border-right: 2px solid var(--accent); }}
"""


def soft_css(t: dict) -> str:
    """Notis theme only: frosted glass, 28px radii, pill controls, lavender marker highlight, airy sentence-case type."""
    if not t.get("soft"):
        return ""
    return f"""
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {{ background:
  radial-gradient(900px 600px at 8% -5%, #d9ccf7 0%, transparent 60%),
  radial-gradient(800px 600px at 100% 10%, #f8d9c6 0%, transparent 55%),
  radial-gradient(900px 700px at 50% 120%, #dfe7c4 0%, transparent 60%), {t['bg']} !important; background-attachment: fixed; }}
* {{ font-family: 'Plus Jakarta Sans', 'Inter', system-ui, sans-serif; }}
h1, h2, h3, h4, .sp-display, .sp-kpi .val, [data-testid="stMetricValue"] {{ font-family: 'Plus Jakarta Sans', sans-serif !important; font-weight: 600 !important; letter-spacing: -0.03em; }}
.sp-top {{ border-radius: 999px; background: rgba(255,255,255,.6); backdrop-filter: blur(14px); border: 1px solid #fff; color: var(--muted);
  font-family: 'Plus Jakarta Sans', sans-serif; text-transform: none; letter-spacing: 0; font-size: .8rem; padding: 9px 20px; }}
.sp-top b {{ color: var(--text); font-weight: 700; }}
.sp-hero {{ border-radius: 32px; border: 1px solid #fff; background: rgba(255,255,255,.45); backdrop-filter: blur(18px); box-shadow: 0 24px 60px rgba(90,70,150,.12); padding: 10px; gap: 10px; }}
.sp-mosaic {{ border-radius: 24px; background: radial-gradient(circle at 30% 30%, #f3f7e4 0%, #c9d8a8 38%, #9fb878 70%, #6f8a52 100%); overflow:hidden; }}
.sp-mosaic::before {{ background: radial-gradient(260px 160px at 70% 25%, rgba(255,255,255,.7), transparent 70%), radial-gradient(220px 180px at 20% 85%, rgba(60,80,40,.45), transparent 70%);
  background-size: auto; filter: blur(6px); }}
.sp-mosaic::after, .sp-mosaic i {{ display:none; }}
.sp-mosaic .tag {{ color:#fff; font-family:'Plus Jakarta Sans',sans-serif; font-size:1.15rem; font-weight:500; letter-spacing:-.01em; text-transform:none; left:20px; bottom:18px; text-shadow: 0 1px 12px rgba(0,0,0,.25); }}
.sp-sheet {{ background: transparent; padding: 22px 26px; }}
.sp-sheet h1 {{ font-size: clamp(1.9rem, 3.6vw, 3rem); line-height: 1.08; letter-spacing: -0.035em; font-weight: 600 !important; }}
.sp-sheet h1 em {{ font-style: normal; background: #d8ccfa; padding: 0 .18em; border-radius: 8px; box-decoration-break: clone; -webkit-box-decoration-break: clone; color: var(--text); }}
.sp-sheet .sp-chip.acc {{ background: var(--text); color: #fff; }}
.sp-chip {{ background: rgba(255,255,255,.7); border-color: #fff; }}
.sp-kpi, .sp-card, .sp-disclaimer, .sp-demo, [data-testid="stExpander"] {{ background: rgba(255,255,255,.62) !important; backdrop-filter: blur(16px); border: 1px solid #fff !important;
  border-radius: 28px !important; box-shadow: 0 10px 34px rgba(90,70,150,.08); }}
.sp-kpi:hover {{ transform: translateY(-3px); border-color: #fff; box-shadow: 0 16px 40px rgba(90,70,150,.16); }}
.sp-kpi .val {{ font-size: 2.4rem; }}
.sp-kpi .lbl {{ text-transform: none; letter-spacing: 0; font-size: .8rem; padding-right: 40px; overflow-wrap: normal; word-break: normal; }}
.sp-kpi .ring {{ width: 34px; height: 34px; right: 14px; top: 14px; }}
.sp-kpi .ring::after {{ inset: 5px; }}
.sp-kpi {{ padding: 16px 16px; }}
.sp-kpi .ring::after {{ background: #fbfaf9; }}
.sp-drop {{ border-left: 1px solid #fff; box-shadow: inset 5px 0 0 var(--low), 0 10px 34px rgba(90,70,150,.08); }}
.sp-win {{ background: linear-gradient(135deg, #d8ccfa, #f8d9c6); border: 1px solid #fff; border-radius: 28px; color: var(--text); }}
.sp-disclaimer {{ background: rgba(255,246,222,.8) !important; border: 1px solid #fff !important; }}
.sp-demo {{ background: rgba(248,217,198,.55) !important; border: 1px dashed {t['accent2']} !important; box-shadow:none; }}
.sp-ts {{ background: #ece6fb; border: none; color: var(--text); border-radius: 999px; padding: 3px 12px; }}
.sp-ev {{ background: #ece6fb; border: none; }}
.sp-level span {{ border-radius: 999px; }}
.sp-step .n {{ background: var(--text); color: #fff; }}
.stTabs [data-baseweb="tab-list"] {{ background: rgba(255,255,255,.55); backdrop-filter: blur(14px); border-radius: 26px; padding: 5px; gap: 2px; border: 1px solid #fff; flex-wrap: wrap; overflow: visible; }}
.stTabs [data-baseweb="tab"] p {{ font-size: .82rem; }}
.stTabs [data-baseweb="tab"] {{ border: none; border-radius: 999px; background: transparent; padding: 8px 14px; }}
.stTabs [aria-selected="true"] {{ background: #fff !important; box-shadow: 0 4px 14px rgba(90,70,150,.14); }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display:none; }}
div.stButton > button, div.stDownloadButton > button {{ border-radius: 999px; background: rgba(255,255,255,.8); border: 1px solid #fff; box-shadow: 0 4px 14px rgba(90,70,150,.08); }}
div.stButton > button:hover, div.stDownloadButton > button:hover {{ background: #fff; color: var(--text); border-color: #d8ccfa; }}
div.stButton > button[kind="primary"] {{ background: var(--text); color: #fff; border: none; box-shadow: 0 10px 24px rgba(27,27,31,.25); }}
div.stButton > button[kind="primary"] p {{ color: #fff !important; }}
div.stButton > button[kind="primary"]:hover {{ color: #fff; filter: none; background: #34303f; }}
textarea, input, [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div, [data-testid="stFileUploaderDropzone"] {{
  background: rgba(255,255,255,.7) !important; border-radius: 22px !important; border: 1px solid #fff !important; }}
[data-testid="stSidebar"] > div:first-child {{ background: rgba(255,255,255,.55); backdrop-filter: blur(18px); border-right: 1px solid #fff; }}
[data-testid="stButtonGroup"] button {{ border-radius: 999px !important; background: rgba(255,255,255,.7) !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[kind*="Active"] {{ background: var(--text) !important; color: #fff !important; }}
[data-testid="stAlertContainer"] {{ border-radius: 22px !important; }}
"""


def css(t: dict) -> str:
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Barlow+Condensed:wght@700;800&family=Space+Mono:wght@400;700&family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500&display=swap');
:root {{
  --bg:{t['bg']}; --panel:{t['panel']}; --panel2:{t['panel2']}; --border:{t['border']};
  --text:{t['text']}; --muted:{t['muted']}; --accent:{t['accent']}; --accent2:{t['accent2']};
  --low:{t['low']}; --high:{t['high']}; --good:{t['good']}; --warn:{t['warn']}; --bad:{t['bad']};
}}
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {{ background: var(--bg) !important; color: var(--text); }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stSidebar"] > div:first-child {{ background: var(--panel); border-right: 1px solid var(--border); }}
* {{ font-family: 'Inter', system-ui, sans-serif; }}
h1, h2, h3, h4, .sp-display {{ font-family: 'Space Grotesk', 'Inter', sans-serif !important; letter-spacing: -0.01em; color: var(--text) !important; }}
p, li, label, span, div {{ color: inherit; }}
code, .mono {{ font-family: 'JetBrains Mono', monospace !important; }}
.block-container {{ padding-top: 1.2rem; max-width: 1400px; }}

/* hero: mosaic panel + sheet */
.sp-top {{ display:flex; justify-content:space-between; gap:12px; padding: 7px 12px; margin-bottom: 8px; background: var(--panel);
  border: 1px solid var(--border); font-family:'Space Mono',monospace; font-size:.7rem; letter-spacing:.08em; text-transform:uppercase; color: var(--muted); }}
.sp-top b {{ color: var(--accent); }}
.sp-hero {{ display:grid; grid-template-columns: minmax(180px, 38%) 1fr; margin-bottom: 14px; border: 1px solid var(--border); border-radius: {'0' if t['sharp'] else '22px'}; overflow:hidden; }}
.sp-mosaic {{ position:relative; min-height: 250px; background:
  linear-gradient(135deg, {t['accent']} 0%, {t['accent2']} 55%, #050805 100%); }}
.sp-mosaic::before {{ content:''; position:absolute; inset:0; background-image:
  linear-gradient(rgba(5,8,5,.55) 1px, transparent 1px), linear-gradient(90deg, rgba(5,8,5,.55) 1px, transparent 1px);
  background-size: 14px 14px; }}
.sp-mosaic::after {{ content:''; position:absolute; inset:0; background: #050805;
  clip-path: polygon(0 0, 100% 0, 100% 38%, 78% 38%, 78% 56%, 56% 56%, 56% 74%, 34% 74%, 34% 100%, 0 100%); opacity:.92; }}
.sp-mosaic i {{ position:absolute; z-index:2; width:46px; height:46px; background: {t['accent']}; }}
.sp-mosaic i:nth-child(1) {{ right:0; bottom:0; width:92px; height:46px; }}
.sp-mosaic i:nth-child(2) {{ right:46px; bottom:46px; width:46px; background: var(--sheet-text, #000); opacity:.25; }}
.sp-mosaic .tag {{ position:absolute; z-index:3; left:14px; bottom:12px; font-family:'Space Mono',monospace; font-size:.66rem; letter-spacing:.08em;
  color: {t['text']}; text-transform:uppercase; line-height:1.5; }}
.sp-sheet {{ background: {t['sheet']}; color: {t['sheet_text']}; padding: 26px 30px; }}
.sp-sheet h1 {{ font-size: clamp(2rem, 4.6vw, 3.9rem); line-height: .92; margin: 0 0 12px 0; color: {t['sheet_text']} !important; }}
.sp-sheet h1 em {{ font-style: normal; color: {t['sheet_accent']}; }}
.sp-sheet .tag {{ color: {t['sheet_text']}; opacity:.78; font-size: .98rem; max-width: 62ch; }}
.sp-sheet .sp-chip {{ background: transparent; color: {t['sheet_text']}; border-color: {t['sheet_text']}55; }}
.sp-sheet .sp-chip.acc {{ background: {t['sheet_text']}; color: {t['sheet']}; border-color: {t['sheet_text']}; }}
@media (max-width: 800px) {{ .sp-hero {{ grid-template-columns: 1fr; }} .sp-mosaic {{ min-height: 120px; }} }}
.sp-chip {{ display:inline-block; padding: 3px 10px; border-radius: 999px; font-size: .78rem; font-weight: 600;
  border: 1px solid var(--border); background: var(--panel2); color: var(--text); margin-right: 6px; }}
.sp-chip.on {{ border-color: {t['good']}; color: {t['good']}; }}
.sp-chip.off {{ color: var(--muted); }}
.sp-chip.acc {{ border-color: var(--accent); color: var(--accent); }}

/* disclaimer */
.sp-disclaimer {{ display:flex; gap:10px; align-items:center; border-radius: 14px; padding: 10px 14px; margin: 6px 0 14px 0;
  background: {t['warn']}1f; border: 1px solid {t['warn']}66; font-size: .92rem; }}
.sp-disclaimer b {{ color: var(--text); }}
.sp-demo {{ border-radius: 12px; padding: 8px 12px; margin: 6px 0; background: {t['accent2']}1c; border: 1px dashed {t['accent2']}; font-size:.86rem; }}

/* KPI cards */
.sp-kpis {{ display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap: 12px; margin: 8px 0 6px 0; }}
.sp-kpi {{ background: var(--panel); border: 1px solid var(--border); border-radius: 18px; padding: 14px 16px; position: relative;
  transition: transform .15s ease, border-color .15s ease; }}
.sp-kpi:hover {{ transform: translateY(-2px); border-color: var(--accent); }}
.sp-kpi .lbl {{ padding-right: 52px; color: var(--muted); font-size: .78rem; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }}
.sp-kpi .val {{ font-family: 'Space Grotesk', sans-serif; font-size: 2.1rem; font-weight: 700; line-height: 1.1; color: var(--text); }}
.sp-kpi .sub {{ color: var(--muted); font-size: .78rem; }}
.sp-kpi .val {{ white-space: nowrap; }}
.sp-kpi .ring {{ position:absolute; right: 14px; top: 14px; width: 46px; height: 46px; border-radius: 50%; }}
.sp-kpi .ring::after {{ content:''; position:absolute; inset:6px; border-radius:50%; background: var(--panel); }}
.sp-delta-up {{ color: {t['good']}; font-weight: 700; font-size: .9rem; vertical-align: middle; }}
.sp-delta-down {{ color: {t['bad']}; font-weight: 700; font-size: .9rem; vertical-align: middle; }}

/* cards */
.sp-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 18px; padding: 16px 18px; margin-bottom: 12px; }}
.sp-card h4 {{ margin: 0 0 6px 0; }}
.sp-drop {{ border-left: 5px solid var(--low); }}
.sp-ts {{ font-family: 'JetBrains Mono', monospace; font-weight: 600; font-size: .95rem; background: var(--panel2);
  border: 1px solid var(--border); padding: 2px 8px; border-radius: 8px; }}
.sp-score {{ display:inline-block; min-width: 44px; text-align:center; font-weight: 700; border-radius: 10px; padding: 3px 8px; color: #fff; }}
.sp-ev {{ display:inline-block; font-size:.8rem; padding: 2px 9px; border-radius: 999px; margin: 3px 4px 0 0;
  background: {t['accent']}1f; border: 1px solid {t['accent']}55; }}
.sp-bar {{ height: 8px; border-radius: 6px; background: var(--panel2); overflow: hidden; border: 1px solid var(--border); }}
.sp-bar > i {{ display:block; height:100%; background: var(--accent); }}
.sp-old {{ text-decoration: line-through; color: var(--muted); }}
.sp-new {{ border-left: 3px solid {t['high']}; padding-left: 8px; margin: 3px 0; }}
.sp-oldline {{ border-left: 3px solid {t['low']}; padding-left: 8px; margin: 3px 0; color: var(--muted); }}
.sp-level {{ display:flex; gap:6px; }}
.sp-level span {{ flex:1; text-align:center; padding: 6px 4px; border-radius: 10px; font-size: .78rem; font-weight: 700;
  border: 1px solid var(--border); color: var(--muted); }}
.sp-level span.done {{ background: {t['good']}22; border-color: {t['good']}; color: {t['good']}; }}
.sp-step {{ display:flex; gap:12px; align-items:flex-start; margin: 8px 0; }}
.sp-step .n {{ flex: 0 0 30px; height: 30px; border-radius: 50%; background: var(--accent); color: #fff; display:flex;
  align-items:center; justify-content:center; font-weight:700; }}
.sp-win {{ border-radius: 16px; padding: 14px 18px; background: {t['high']}1c; border: 1px solid {t['high']}; font-size: 1.05rem; }}

/* streamlit widgets */
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; flex-wrap: wrap; }}
.stTabs [data-baseweb="tab"] {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px 12px 0 0;
  padding: 8px 12px; color: var(--muted); }}
.stTabs [aria-selected="true"] {{ color: var(--text) !important; border-color: var(--accent) !important; }}
div.stButton > button, div.stDownloadButton > button {{ border-radius: 12px; border: 1px solid var(--border);
  background: var(--panel2); color: var(--text); font-weight: 600; transition: all .15s ease; }}
div.stButton > button:hover, div.stDownloadButton > button:hover {{ border-color: var(--accent); color: var(--accent); transform: translateY(-1px); }}
div.stButton > button[kind="primary"] {{ background: linear-gradient(90deg, {t['accent']}, {t['accent2']}); color: {t['on']}; border: none; }}
div.stButton > button[kind="primary"]:hover {{ color: #fff; filter: brightness(1.08); }}
textarea, input {{ border-radius: 12px !important; }}
[data-testid="stMetricValue"] {{ font-family: 'Space Grotesk', sans-serif; }}
[data-testid="stExpander"] {{ border-radius: 14px; border: 1px solid var(--border); background: var(--panel); }}
/* make every widget follow the chosen theme (Streamlit's base theme is fixed in config.toml) */
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label, [data-testid="stMetricLabel"] p, [data-testid="stMetricValue"],
[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li,
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label, [data-testid="stSidebar"] span, .stRadio label, .stCheckbox label,
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p, [data-baseweb="tab"] p {{ color: var(--text) !important; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: var(--muted) !important; }}
textarea, input, [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div,
[data-testid="stFileUploaderDropzone"], [data-testid="stNumberInputContainer"] {{ background: var(--panel) !important; color: var(--text) !important; border-color: var(--border) !important; }}
[data-testid="stFileUploaderDropzone"] * {{ color: var(--text) !important; }}
[data-testid="stSidebar"] [data-baseweb="tag"] {{ background: var(--accent) !important; }}
[data-testid="stSidebar"] [data-baseweb="tag"] span {{ color: #fff !important; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-color: var(--border) !important; }}
[data-testid="stToolbar"] {{ opacity: .6; }}
[data-testid="stAlertContainer"], [data-testid="stAlert"] > div {{ background: var(--panel2) !important; border: 1px solid var(--border); }}
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] div {{ color: var(--text) !important; }}
[data-testid="stExpander"] details, [data-testid="stExpander"] summary {{ background: var(--panel) !important; }}
[data-testid="stButtonGroup"] button {{ background: var(--panel2) !important; color: var(--text) !important; border-color: var(--border) !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[aria-pressed="true"],
[data-testid="stButtonGroup"] button[kind*="Active"] {{ background: var(--accent) !important; color: #fff !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] p, [data-testid="stButtonGroup"] button[kind*="Active"] p {{ color: #fff !important; }}
[data-testid="stFileUploaderDropzone"] button, [data-baseweb="input"] button, [data-baseweb="input"] > div,
[data-baseweb="base-input"] > div {{ background: var(--panel2) !important; color: var(--text) !important; }}
[data-testid="stChatInput"], [data-testid="stChatInput"] textarea {{ background: var(--panel) !important; color: var(--text) !important; }}
@media (max-width: 900px) {{ .sp-kpis {{ grid-template-columns: repeat(2, minmax(0,1fr)); }} }}
{sharp_css(t)}
{soft_css(t)}
</style>
"""


def score_color(v: float, t: dict) -> str:
    """Badge colour for a 0-100 score (text label always printed beside it)."""
    if v >= 65:
        return t["high"]
    if v >= 45:
        return "#7c7c86"
    return t["low"]
