"""Two themes: 'Night' (Magicroll's near-black site) and 'Paper' (the Quest brief's cream cards).

Data colours follow one rule: attention is DIVERGING around 50 (the point where hazard = h0).
Red = viewers leaking, grey = neutral, blue = holding. Never red-vs-green (colour-blind safe).
"""

THEMES = {
    "Night": {
        "bg": "#0a0a0c", "panel": "#141418", "panel2": "#1b1b21", "border": "#2a2a33",
        "text": "#efefef", "muted": "#9c9c9c", "accent": "#a78bfa", "accent2": "#f472b6",
        "low": "#eb6263", "mid": "#383838", "high": "#338ced", "series_before": "#e76624",
        "series_after": "#338ced", "good": "#0aac23", "warn": "#fbb315", "bad": "#dc3c3d",
        "grid": "#26262c", "plot_bg": "#141418", "template": "plotly_dark",
    },
    "Paper": {
        "bg": "#f7f3ea", "panel": "#ffffff", "panel2": "#fbf8f1", "border": "#e8e1d3",
        "text": "#191919", "muted": "#666666", "accent": "#3451d1", "accent2": "#e5603b",
        "low": "#ec4647", "mid": "#efefef", "high": "#257de0", "series_before": "#f47230",
        "series_after": "#257de0", "good": "#008a17", "warn": "#f2a600", "bad": "#dc3c3d",
        "grid": "#eee8dc", "plot_bg": "#ffffff", "template": "plotly_white",
    },
}


def attention_colorscale(t: dict):
    """0 -> red, 50 -> neutral grey, 100 -> blue."""
    return [[0.0, t["low"]], [0.5, t["mid"]], [1.0, t["high"]]]


def css(t: dict) -> str:
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500&display=swap');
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

/* hero */
.sp-hero {{ position: relative; overflow: hidden; border-radius: 22px; padding: 26px 30px; margin-bottom: 14px;
  background: radial-gradient(1200px 300px at 10% -40%, {t['accent']}33, transparent 60%),
              radial-gradient(900px 300px at 90% 140%, {t['accent2']}2e, transparent 60%), var(--panel);
  border: 1px solid var(--border); }}
.sp-hero h1 {{ font-size: 2.15rem; margin: 0 0 4px 0; }}
.sp-hero .tag {{ color: var(--muted); font-size: 1.02rem; }}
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
div.stButton > button[kind="primary"] {{ background: linear-gradient(90deg, {t['accent']}, {t['accent2']}); color: #fff; border: none; }}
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
</style>
"""


def score_color(v: float, t: dict) -> str:
    """Badge colour for a 0-100 score (text label always printed beside it)."""
    if v >= 65:
        return t["high"]
    if v >= 45:
        return "#7c7c86"
    return t["low"]
