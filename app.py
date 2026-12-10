"""Swipe Predictor — find the exact second viewers will swipe away, before the episode is made.

Run:  streamlit run app.py
Works with no API key (offline rule judge); add ANTHROPIC_API_KEY / GEMINI_API_KEY for the AI judges.
"""
from __future__ import annotations

import html
import json
import statistics
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from engine import aggregate, cases, events, extras, library, llm, parse, pipeline, score, timing, views
from engine.aggregate import DIM_LABEL, DIMS
from engine.timing import fmt_ts
from ui import charts
from ui.player import player_html
from ui.theme import THEMES, css, score_color

ROOT = Path(__file__).resolve().parent
SAMPLES = {
    "🕶️ Hidden identity & revenge (library trope)": "05_hidden_identity_revenge.txt",
    "💪 Strong draft": "01_strong_english.txt",
    "🐢 Weak draft (slow exposition)": "02_weak_english.txt",
    "🇮🇳 Hinglish episode": "03_hinglish.txt",
}
DISCLAIMER = extras.DISCLAIMER

st.set_page_config(page_title="Swipe Predictor · for Magicroll", page_icon="🎬", layout="wide",
                   initial_sidebar_state="expanded")

# ----------------------------------------------------------------------------- state
ss = st.session_state
for k, v in {"theme": "Notis", "result": None, "before": None, "fixes": None, "cache": {}, "chat": [],
             "keys": {}, "lib_df": None, "sel_sec": None, "script": "", "auto_run": False, "ab": None,
             "series": None, "bt": None, "tuned": None, "overrides": {}, "level3": False}.items():
    if k not in ss:
        ss[k] = v
llm.set_session_keys(ss["keys"])


def read_sample(name: str) -> str:
    return (ROOT / "samples" / name).read_text(encoding="utf-8")


def load_sample(fname: str):
    ss["script"] = read_sample(fname)
    ss["auto_run"] = True


def use_script_from(key: str):
    ss["script"] = ss.get(key, "")
    ss["auto_run"] = True


def load_result(r: dict):
    ss.update(result=r, before=None, fixes=None, level3=False)
    ss["script"] = r["meta"].get("script", "")


@st.cache_data(show_spinner=False)
def _default_obs():
    return library.load_observations()


def get_library() -> pipeline.Library:
    df = ss["lib_df"] if ss["lib_df"] is not None else _default_obs()
    return pipeline.Library(df)


# ----------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### 🎬 Swipe Predictor")
    st.caption("Pre-render swipe check for micro-drama scripts · built for Magicroll AI's script-to-video flow")
    ss["theme"] = st.segmented_control("Theme", ["Notis", "Grid", "Night", "Paper"], default=ss["theme"], key="theme_ctl") or ss["theme"]
    prov = llm.available_providers()
    chips = "".join(f'<span class="sp-chip {"on" if prov[p] else "off"}">{"●" if prov[p] else "○"} {lbl}</span>'
                    for p, lbl in (("claude", "Claude"), ("gemini", "Gemini")))
    st.markdown(chips + ('<span class="sp-chip acc">● Rule judge</span>'), unsafe_allow_html=True)
    if not (prov["claude"] or prov["gemini"]):
        st.info("Offline mode: the rule judge scores everything. Add a key below for the AI judges.", icon="🔌")

    with st.expander("🔑 API keys (this session only)", expanded=not (prov["claude"] or prov["gemini"])):
        k1 = st.text_input("ANTHROPIC_API_KEY", type="password", value=ss["keys"].get("ANTHROPIC_API_KEY", ""))
        k2 = st.text_input("GEMINI_API_KEY", type="password", value=ss["keys"].get("GEMINI_API_KEY", ""))
        if st.button("Use these keys", width="stretch"):
            ss["keys"] = {"ANTHROPIC_API_KEY": k1.strip(), "GEMINI_API_KEY": k2.strip()}
            llm.set_session_keys(ss["keys"])
            ss["cache"] = {}
            st.rerun()
        st.caption("Kept in memory for this browser tab only. Never written to disk. Prefer Streamlit secrets for the deployed app.")

    defaults = pipeline.settings_default()
    judge_opts = [j for j in ("claude", "gemini", "claude_fast") if prov.get(j)] + ["rules"]
    judges = st.multiselect("Judges (ensemble → confidence band)", judge_opts, default=defaults["judges"],
                            help="Median of the judges is the score; their min–max is the shaded band.")
    timing_mode = st.radio("Timing", ["syllable", "brief"], horizontal=True,
                           format_func=lambda m: "Syllables (4/s, Indic-aware)" if m == "syllable" else "Brief (2.5 words/s)")
    with st.expander("🧠 Advanced layers", expanded=False):
        has_ai = prov["claude"] or prov["gemini"]
        fast = st.toggle("Fast demo mode", value=False, help="Beat checker off, one viewer run per persona, one judge run. Use when the network is slow.")
        st.caption("Each layer is optional and falls back to the base result if it fails." + ("" if has_ai else " No AI key: AI-only parts are skipped, code checks still run."))
        L = {}
        L["USE_BEAT_CHECKER"] = st.checkbox("Beat checker (fix bad splits)", True, disabled=fast)
        L["USE_GENRE"] = st.checkbox("Genre detector + genre weights", True, help="Weights per genre are assumptions, not fitted values.")
        L["USE_VERIFIER"] = st.checkbox("Verifier (check reasons vs numbers)", True)
        L["USE_VIEWER_PANEL"] = st.checkbox("Simulated viewer panel", True)
        L["JUDGE_RUNS"] = st.slider("Judge runs (median)", 1, 3, 3, disabled=fast, help="Each AI judge scores this many times; the median is used.")
        L["REWRITE_CANDIDATES"] = st.slider("Rewrite candidates", 1, 3, 3, help="Best safe candidate wins; the others are shown as alternatives.")
        L["USE_CALIBRATION"] = st.checkbox("Calibration (needs real backtest)", False, help="Only applies when fitted on 3+ real videos.")
        L["FAST_DEMO"] = fast
    settings = {**defaults, "judges": judges or ["rules"], "timing_mode": timing_mode, "layers": L,
                "params": ss["tuned"] or dict(aggregate.DEFAULT_PARAMS)}

    st.markdown("---")
    lv1 = ss["result"] is not None
    lv2 = lv1
    lv3 = ss["level3"]
    st.markdown('<div class="sp-level">' + "".join(
        f'<span class="{"done" if ok else ""}">{n}<br>{lbl}</span>' for n, lbl, ok in
        (("Lv1", "Read", lv1), ("Lv2", "Predict", lv2), ("Lv3", "Fix", lv3))) + "</div>", unsafe_allow_html=True)
    st.markdown("---")
    st.caption("🔒 Scripts stay in this session's memory (SHA-256 cache). Script and rewrite text are never stored. Only anonymous signals (scores, fired patterns, accept/reject and override choices) are logged to improve the model. "
               "Library data: hand-noted Most Replayed + official YouTube Data API comments (no names kept).")

t = THEMES[ss["theme"]]
st.markdown(css(t), unsafe_allow_html=True)
st.markdown("""<style>
.block-container{max-width:1180px;padding-top:1.6rem}
[data-testid="stVerticalBlock"]{gap:1.25rem}
.stTabs [role="tablist"]{gap:.5rem;margin-bottom:1rem}
.sp-card{padding:1.3rem 1.5rem!important;margin:.4rem 0 1rem 0}
h4,h3{margin-top:1.4rem!important}
</style>""", unsafe_allow_html=True)
lib = get_library()

# ----------------------------------------------------------------------------- hero
st.markdown(f"""
<div class="sp-top"><span><b>✺ Swipe Predictor</b> · for Magicroll</span><span>Pre-render QA for micro-dramas</span><span>AI estimates, not audience data</span></div>
<div class="sp-hero">
  <div class="sp-mosaic"><i></i><i></i><div class="tag">Write something,<br>see where they leave.</div></div>
  <div class="sp-sheet">
    <h1>See where viewers swipe away, <em>before you render.</em></h1>
    <div class="tag">Paste a micro-drama script. Get a heatmap, the top drop-offs, and fixes.</div>
    <div style="margin-top:12px">
      <span class="sp-chip acc">Step 1 · Paste</span><span class="sp-chip acc">Step 2 · Predict</span><span class="sp-chip acc">Step 3 · Fix</span>
    </div>
  </div>
</div>
<div class="sp-disclaimer">⚠️ <span><b>{DISCLAIMER}</b></span></div>
""", unsafe_allow_html=True)
if lib.stats["demo"]:
    st.markdown('<div class="sp-demo">🧪 <b>Demo reference library</b> (synthetic rows). Swap in the real hand-logged sheet before judging.</div>',
                unsafe_allow_html=True)


# ----------------------------------------------------------------------------- run helpers
def run_analysis(script: str):
    key = pipeline.script_hash(script, settings)
    if key in ss["cache"]:
        res = ss["cache"][key]
        st.toast("Loaded from cache (same script + settings → same numbers)", icon="♻️")
    else:
        with st.status("Reading the script like a viewer would…", expanded=True) as status:
            labels = {"parse": "① Parsed into beats", "time": "② Built the timeline", "score": "③④ Retrieved patterns & scored every beat",
                      "aggregate": "⑤ Computed attention, hazard and survival", "beatcheck": "② Beat checker"}

            def prog(step, msg):
                status.write(f"**{labels.get(step, step)}** — {msg}")
            try:
                res = pipeline.analyze(script, lib, settings, progress=prog)
            except ValueError as e:
                status.update(label="Nothing to analyse", state="error", expanded=False)
                st.error(str(e), icon="📝")
                return
            events.log_event("analysis", res["meta"]["hash"], events.analysis_payload(res))
            status.update(label=f"Done in {res['elapsed_s']}s · run {res['meta']['hash']}", state="complete", expanded=False)
        ss["cache"][key] = res
    if settings["params"] != aggregate.DEFAULT_PARAMS:
        res = pipeline.reaggregate(res, lib, settings["params"])
    ss.update(result=res, before=None, fixes=None, sel_sec=None, overrides={}, level3=False, chat=[])
    if res["scores"]["errors"]:
        st.warning("Some judges failed and were skipped: " + "; ".join(f"{k}: {v[:120]}" for k, v in res["scores"]["errors"].items()))
    if res["meta"].get("parser_error"):
        st.warning(f"AI parser unavailable, used the offline parser. ({res['meta']['parser_error'][:150]})")


def conf_chip(res, rank):
    c = (res.get("agreement") or {}).get("dropoffs", {}).get(rank)
    if not c or c["confidence"] == "n/a":
        return ""
    cls = {"High": "on", "Medium": "", "Low": "off"}[c["confidence"]]
    return f"<span class='sp-chip {cls}' title='{html.escape(c['note'])}'>{c['confidence']} confidence</span> "


def layer_strip(res):
    """Genre chip, Verified badge, agreement meter; a quiet note for any layer that was unavailable (the base result still shows)."""
    chips = []
    g = res["meta"].get("genre")
    if g:
        chips.append(f"<span class='sp-chip acc' title='Genre weights are assumptions, not fitted values'>Detected: {html.escape(g['label'])} "
                     f"({g['confidence'] * 100:.0f}%)</span>")
    v = res.get("verification")
    if v:
        warn = len(v["low_confidence"])
        chips.append(f"<span class='sp-chip {'on' if not warn else 'off'}'>Verified ✓ {v['passed']}/{v['checked']} beats"
                     f"{f' · ⚠ {warn} low confidence' if warn else ''}</span>")
    ag = res.get("agreement")
    if ag and ag["percent"] is not None:
        chips.append(f"<span class='sp-chip'>Model agreement: {ag['percent']}%</span>")
    if chips:
        st.markdown("".join(chips), unsafe_allow_html=True)
    for name, lab in (("viewer_panel", "Viewer panel"), ("verifier", "Verifier"), ("genre", "Genre detector"), ("beat_checker", "Beat checker")):
        s = res.get("layers", {}).get(name)
        if s and not s["ok"] and not s["skipped"]:
            st.caption(f"ℹ️ {lab} unavailable ({s['error'][:110]}). Showing the base result.")


def kpi_cards(res, before=None):
    h = res["agg"]["headline"]
    hb = before["agg"]["headline"] if before else None

    def card(label, val, sub, pct, key):
        delta = ""
        if hb is not None:
            d = val - hb[key]
            if abs(d) >= 0.05:
                delta = f'<span class="{"sp-delta-up" if d > 0 else "sp-delta-down"}">{"▲" if d > 0 else "▼"} {abs(d):.1f}</span>'
        col = score_color(pct, t)
        return (f'<div class="sp-kpi"><div class="ring" style="background: conic-gradient({col} {pct * 3.6}deg, {t["panel2"]} 0)"></div>'
                f'<div class="lbl">{label}</div><div class="val">{val:.0f}{"%" if key == "completion" else ""} {delta}</div>'
                f'<div class="sub">{sub}</div></div>')
    band = f"judges {h['retention_lo']:.0f}–{h['retention_hi']:.0f}" if "retention_lo" in h else "100 × mean % still watching"
    html = '<div class="sp-kpis">' + card("Retention Score", h["retention"], band, h["retention"], "retention") \
        + card("Predicted completion", h["completion"], "still watching at the last second", h["completion"], "completion") \
        + card("Hook Score", h["hook"], "mean attention, 0–3s", h["hook"], "hook") \
        + card("Cliffhanger Score", h["cliffhanger"], "last 5s", h["cliffhanger"], "cliffhanger")
    up = h["unlock_p"] * 100
    d = ""
    if hb is not None and abs(h["unlock_p"] - hb["unlock_p"]) > 0.001:
        dd = (h["unlock_p"] - hb["unlock_p"]) * 100
        d = f'<span class="{"sp-delta-up" if dd > 0 else "sp-delta-down"}">{"▲" if dd > 0 else "▼"} {abs(dd):.0f}</span>'
    html += (f'<div class="sp-kpi"><div class="ring" style="background: conic-gradient({score_color(up, t)} {up * 3.6}deg, {t["panel2"]} 0)"></div>'
             f'<div class="lbl">Unlock prediction</div><div class="val">{h["unlock_band"]} {d}</div>'
             f'<div class="sub">p = {h["unlock_p"]:.2f} · heuristic</div></div></div>')
    st.markdown(html, unsafe_allow_html=True)


def badge(v):
    return f'<span class="sp-score" style="background:{score_color(v, t)}">{v:.0f}</span>'


# ----------------------------------------------------------------------------- input
c1, c2 = st.columns([2.2, 1])
with c2:
    st.markdown("#### Try a sample")
    for lbl, fn in SAMPLES.items():
        st.button(lbl, on_click=load_sample, args=(fn,), width="stretch", key=f"s_{fn}")
    up = st.file_uploader("…or upload a .txt script", type=["txt", "md", "fountain"], label_visibility="visible")
    if up is not None:
        ss["_upload_txt"] = up.getvalue().decode("utf-8", errors="ignore")
        st.button("Load uploaded script", width="stretch", on_click=use_script_from, args=("_upload_txt",))
    with st.expander("✍️ Script format tips"):
        st.markdown("`NAME: line` for dialogue · `NAME (V.O.): line` for phone/voice-over · `[action]` for scene directions · "
                    "`(beat)` for a pause · `(shouting)` inside a line · `[3s]` to force a beat length · `[CUT TO BLACK.]` to end mid-reveal. "
                    "Hindi (Devanagari), Hinglish and English all work.")
with c1:
    st.text_area("Paste one episode (dialogue + scene directions)", key="script", height=290,
                 placeholder="[Rooftop party. VIKRAM tips a tray of desserts at Meera's feet.]\nVIKRAM: This is what you hire when you pay peanuts.\n…")
    b1, b2, b3 = st.columns([1.4, 1, 1])
    go_btn = b1.button("🔮 Predict swipes", type="primary", width="stretch", disabled=not ss["script"].strip())
    words = timing.count_words(ss["script"])
    b2.metric("Words", words)
    b3.metric("Est. length", fmt_ts(sum(timing.beat_duration(b, timing_mode)[0] for b in parse.parse_offline(ss["script"])["beats"])) if words else "0:00")

if (go_btn or ss["auto_run"]) and ss["script"].strip():
    ss["auto_run"] = False
    run_analysis(ss["script"])

res = ss["result"]

if res:
    st.markdown(f"### {res['meta'].get('title') or 'Episode'} "
                f"<span class='sp-chip'>{res['meta'].get('language')}</span>"
                f"<span class='sp-chip'>{len(res['beats'])} beats · {fmt_ts(res['agg']['duration'])}</span>"
                f"<span class='sp-chip'>judges: {', '.join(res['scores']['judges_used'])}</span>"
                f"<span class='sp-chip mono'>run {res['meta'].get('hash')}</span>", unsafe_allow_html=True)
    for w in res["meta"].get("warnings", []):
        st.warning(w, icon="📏")
    kpi_cards(res, ss["before"] if ss["level3"] else None)
    layer_strip(res)

top = st.tabs(["🧭 Start here", "📊 Dashboard", "🛠 Fix it", "🧰 More tools"], key="main_tabs", on_change="rerun")
guide_tab = top[0]
with top[1]:
    dash = st.tabs(["Overview", "🎬 Playback", "📉 Drop-offs", "🔬 Deep dive"])
with top[3]:
    more = st.tabs(["🅰️🅱️ A/B Openings", "📺 Series Scan", "🎛 What-if Tuner", "✍️ Beat Editor", "💬 Script Doctor", "📚 Library", "🧪 Backtest",
                    "💰 Credit Saver", "📦 Export", "✅ Test Lab", "ℹ️ How it works"])
overview_tab, deep_tab = dash[0], dash[3]
tabs = [dash[1], dash[2], top[2]] + list(more)      # keeps the existing tabs[n] numbering


def need_result():
    st.info("Paste a script (or click a sample) and press **Predict swipes** first.", icon="👆")


# ============================================================================ start here: guide + demo
with guide_tab:
    g = st.columns(3)
    for col, (ico, ttl, sub) in zip(g, [("📝", "1 · Paste", "A script, or pick a sample on the right."), ("🔮", "2 · Predict", "Press the big button. Takes seconds."),
                                         ("🛠", "3 · Fix", "Accept the rewrites. Watch the curve climb.")]):
        col.markdown(f"<div class='sp-card' style='text-align:center'><div style='font-size:2rem'>{ico}</div><b>{ttl}</b><br><small>{sub}</small></div>",
                     unsafe_allow_html=True)
    st.markdown("#### ▶ Demo: the whole flow in one click")
    if st.button("Run the demo on a weak sample script", type="primary", key="demo_run"):
        with st.spinner("Scoring, finding drop-offs, writing fixes, re-scoring…"):
            dset = {**settings, "layers": {"FAST_DEMO": True}}
            before = pipeline.analyze(read_sample("02_weak_english.txt"), lib, dset)
            fixes = pipeline.propose_fixes(before, dset, lib)
            ok = [f for f in fixes if f.get("safety", {}).get("ok", True)]
            ss["demo"] = {"before": before, "fixes": ok, "after": pipeline.apply_fixes(before, ok, lib, dset) if ok else before}
    demo = ss.get("demo")
    if demo:
        step = st.segmented_control("Demo step", ["1 · Script", "2 · Prediction", "3 · Drop-offs", "4 · Fix"], default="1 · Script", key="demo_step",
                                    label_visibility="collapsed") or "1 · Script"
        b4, af = demo["before"], demo["after"]
        if step.startswith("1"):
            st.caption("This is the input: a slow, talky opening.")
            st.code("\n".join(b4["meta"]["script"].splitlines()[:10]), language=None)
        elif step.startswith("2"):
            kpi_cards(b4)
            st.plotly_chart(charts.survival(b4, t), width="stretch", key="demo_surv")
        elif step.startswith("3"):
            d1, d2 = st.columns(2)
            d1.plotly_chart(charts.heat_strip(b4, t, height=120, title="Attention heatmap"), width="stretch", key="demo_heat")
            if b4["agg"]["dropoffs"]:
                d2.plotly_chart(charts.dropoff_bars(b4, t), width="stretch", key="demo_drop")
                top1 = b4["agg"]["dropoffs"][0]
                st.markdown(f"**Biggest drop-off {top1['label']}:** “{html.escape(top1['worst_text'][:90])}”")
            else:
                d2.success("No drop-offs.")
        else:
            m = st.columns(3)
            m[0].metric("Retention", f"{af['agg']['headline']['retention']:.0f}", f"{af['agg']['headline']['retention'] - b4['agg']['headline']['retention']:+.0f}")
            m[1].metric("Hook", f"{af['agg']['headline']['hook']:.0f}", f"{af['agg']['headline']['hook'] - b4['agg']['headline']['hook']:+.0f}")
            m[2].metric("Fixes applied", len(demo["fixes"]))
            st.plotly_chart(charts.survival(af, t, compare=b4, title="% still watching: before vs after"), width="stretch", key="demo_cmp")
        st.caption("Now try your own: paste a script above and press Predict swipes.")
    else:
        st.info("Press the button to see a full example from start to finish.", icon="▶")

# ============================================================================ dashboard overview
with overview_tab:
    if not res:
        need_result()
    else:
        o1, o2 = st.columns([1.6, 1])
        o1.plotly_chart(charts.survival(res, t, height=300), width="stretch", key="ov_surv")
        ag = res.get("agreement") or {}
        o2.plotly_chart(charts.donut(ag["percent"], "Model agreement", t) if ag.get("percent") is not None
                        else charts.donut(res["agg"]["headline"]["completion"], "Predicted completion", t), width="stretch", key="ov_donut")
        o3, o4 = st.columns(2)
        o3.plotly_chart(charts.dim_bars(res, t), width="stretch", key="ov_dims")
        if res["agg"]["dropoffs"]:
            o4.plotly_chart(charts.dropoff_bars(res, t), width="stretch", key="ov_drops")
        else:
            o4.success("No drop-offs. 🎉")
        st.markdown("#### Top fixes")
        for i, line in enumerate(views.writer_summary(res), 1):
            st.markdown(f"**{i}.** {html.escape(line)}")

# ============================================================================ 1. playback
with tabs[0]:
    if not res:
        need_result()
    else:
        _ph = player_html(res, t)
        if hasattr(st, "iframe"):
            st.iframe(_ph, height=660)
        else:
            components.html(_ph, height=660, scrolling=False)
        ev = st.plotly_chart(charts.heat_strip(res, t, selected=ss["sel_sec"]), width="stretch",
                             on_select="rerun", selection_mode="points", key="strip", config={"displayModeBar": False})
        try:
            pts = ev["selection"]["points"]
        except Exception:  # noqa: BLE001
            pts = []
        agg = res["agg"]
        n = len(agg["A"])
        if pts:
            x = int(round(pts[0].get("x", 0)))
            if x != ss.get("last_pt"):
                ss["last_pt"] = x
                ss["sec_slider"] = min(x, n - 1)
        if ss.get("sec_slider", 0) > n - 1:
            ss["sec_slider"] = n - 1
        sec = st.slider("Inspect second (or click the strip)", 0, max(1, n - 1), format="%d s", key="sec_slider")
        ss["sel_sec"] = sec
        b = res["beats"][agg["beat_index"][sec]]
        s = agg["adjusted"][b["id"]]
        cA, cB = st.columns([1, 1.4])
        with cA:
            st.plotly_chart(charts.radar(s, t, {d: s.get(f"{d}_lo", s[d]) for d in DIMS}, {d: s.get(f"{d}_hi", s[d]) for d in DIMS}),
                            width="stretch", config={"displayModeBar": False})
        with cB:
            who = html.escape((b.get("speaker") + ": ") if b.get("speaker") else f"[{b['type']}] ")
            st.markdown(f"<div class='sp-card'><span class='sp-ts'>{fmt_ts(b['start'])}–{fmt_ts(b['end'])}</span> "
                        f"&nbsp;beat #{b['id']} · attention {badge(agg['A'][sec])} · "
                        f"{100 * agg['R'][sec]:.0f}% still watching<h4 style='margin-top:10px'>{who}{html.escape(b['text'])}</h4>"
                        f"<div style='color:{t['muted']}'>{html.escape(b.get('scene_direction') or '')}</div>"
                        f"<p style='margin-top:8px'><b>Why:</b> {html.escape(s.get('reason') or '')}</p>"
                        + "".join(f"<span class='sp-ev'><b>{p}</b> · {lib.evidence.get(p, {}).get('text', '')}</span>" for p in s.get("patterns", []))
                        + "</div>", unsafe_allow_html=True)
            with st.expander("🔍 Under the hood for this beat"):
                st.markdown("**Scores (median of judges, after pattern rules + open-question ledger)**")
                st.dataframe(pd.DataFrame([{**{DIM_LABEL[d]: int(s[d]) for d in DIMS}}]), hide_index=True, width="stretch")
                st.markdown(f"Open questions after this beat: **{agg['loops_after'][b['id'] - 1]}** "
                            f"(Curiosity +{s.get('loop_bonus', 0):.0f}{', resolution sag −5' if s.get('sag') else ''}) · "
                            f"fatigue F(t) = **{agg['F'][sec]:.2f}** · hazard h(t) = **{agg['h'][sec]:.4f}**/s")
                if s.get("applied"):
                    st.markdown("Pattern rules enforced in code: " + " · ".join(f"`{a}`" for a in s["applied"]))
                st.markdown(f"Timing: `{json.dumps(b.get('timing', {}), ensure_ascii=False)}`")
                st.markdown("**Each judge's reason**")
                for j, r in s.get("judge_reasons", {}).items():
                    st.markdown(f"- **{j}**: {r}")
                if b.get("question_opened"):
                    st.markdown("Opens: " + "; ".join(f"`{q['id']}` {q['q']}" for q in b["question_opened"]))
        st.plotly_chart(charts.dims_grid(res, t), width="stretch", config={"displayModeBar": False})
        cc1, cc2 = st.columns(2)
        cc1.plotly_chart(charts.survival(res, t), width="stretch", config={"displayModeBar": False})
        cc2.plotly_chart(charts.attention_line(res, t), width="stretch", config={"displayModeBar": False})
        if len(res["scores"]["per_judge"]) > 1:
            with st.expander("⚖️ How much do the judges agree?"):
                st.plotly_chart(charts.judges_compare(res, t), width="stretch")
                st.caption("Each line is one judge. Wide gaps = low confidence; the shaded band on the attention chart is their min–max.")

# ============================================================================ 2. drop-offs
with tabs[1]:
    if not res:
        need_result()
    else:
        agg = res["agg"]
        st.markdown("#### Where viewers are predicted to swipe away")
        st.caption("A drop-off = a window (after 0:03) where the hazard is >1.5× the episode median or attention falls under 40. "
                   "Ranked by predicted share of the audience lost inside the window.")
        if not agg["dropoffs"]:
            st.success("No window crosses the drop-off threshold. 🎉")
        for d in agg["dropoffs"]:
            ex_lines = []
            for p in d["patterns"]:
                for e, ln in zip(p.get("examples", []), p.get("lines", [])):
                    ex_lines.append(f"<li><span class='mono'>{html.escape(e)}</span>: {html.escape(ln)}</li>")
            st.markdown(
                f"<div class='sp-card sp-drop'><div style='display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap'>"
                f"<div><span class='sp-ts'>{d['label']}</span> &nbsp;<b>Drop-off #{d['rank']}</b> · "
                f"predicted −{d['viewers_lost']:.1f} pts of audience · hazard {d['hazard_vs_median'] or '–'}× median</div>"
                f"<div>{conf_chip(res, d['rank'])}{badge(d['mean_attention'])}</div></div>"
                f"<h4 style='margin:10px 0 4px 0'>“{html.escape(d['worst_text'][:140])}”</h4>"
                f"<p><b>Drop-off risk:</b> {', '.join(d['weak_dims'])}. {html.escape(d['reason'] or '')}</p>"
                + "".join(f"<span class='sp-ev'><b>{p['id']}</b> {p['name']} · {p.get('text', '')}</span>" for p in d["patterns"])
                + (f"<details style='margin-top:8px'><summary>Real examples from our library</summary><ul>{''.join(ex_lines)}</ul></details>" if ex_lines else "")
                + "</div>", unsafe_allow_html=True)
        st.markdown("#### Moment by moment (the brief's format)")
        rows = []
        for b in res["beats"]:
            s = agg["adjusted"][b["id"]]
            secs = agg["A"][int(b["start"]): max(int(b["start"]) + 1, int(round(b["end"])))]
            a = statistics.fmean(secs) if secs else agg["A"][min(int(b["start"]), len(agg["A"]) - 1)]
            verdict = ("Strong hook" if b["start"] < 3 and a >= 70 else "Strong cliffhanger" if b["end"] > agg["duration"] - 5 and a >= 70
                       else "Drop-off risk" if a < 45 else "Holding" if a >= 60 else "Neutral")
            rows.append({"Time": f"{fmt_ts(b['start'])}–{fmt_ts(b['end'])}", "Moment": ((b.get("speaker") + ": ") if b.get("speaker") else "") + b["text"],
                         "Score": round(a), "Verdict": verdict, "Why": s.get("reason", ""), "Patterns": ", ".join(s.get("patterns", []))})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=420,
                     column_config={"Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d")})
        top = sorted(rows, key=lambda r: r["Score"], reverse=True)[:3]
        st.markdown("**Strongest moments:** " + " · ".join(f"`{r['Time']}` {r['Moment'][:50]}… ({r['Score']})" for r in top))

# ============================================================================ 3. fix lab
with tabs[2]:
    if not res:
        need_result()
    else:
        st.markdown("#### 🛠 Fix Lab: rewrite only the weak moments, then re-score")
        st.caption("Targets: each top drop-off, plus the opening if Hook < 60 and the ending if Cliffhanger < 60. "
                   "Rewrites are original, pass a safety check, and change nothing until you accept them.")
        base = ss["before"] if (ss["level3"] and ss["before"]) else res
        fa, fb = st.columns([1, 2])
        if fa.button("✨ Generate fixes", type="primary", width="stretch"):
            with st.spinner("Rewriting the weak beats…"):
                ss["fixes"] = pipeline.propose_fixes(base, settings, lib)
            if not ss["fixes"]:
                st.success("Nothing to fix: no drop-offs and the hook and cliffhanger are both 60+.")
        if base["meta"].get("rewrite_error"):
            fb.warning(f"AI rewriter unavailable, used offline templates. ({base['meta']['rewrite_error'][:120]})")
        accepted = []
        for i, f in enumerate(ss["fixes"] or []):
            with st.container(border=True):
                h1, h2 = st.columns([3, 1])
                safe = f.get("safety", {}).get("ok", True)
                h1.markdown(f"**{f['label']}** · <span class='sp-chip acc'>{f['technique']}</span> "
                            f"<span class='sp-chip {'on' if safe else 'off'}'>{'✓ safety & originality' if safe else '⚠ needs review'}</span> "
                            f"<span class='sp-chip'>{f.get('source')}</span>", unsafe_allow_html=True)
                take = h2.toggle("Accept", value=safe, key=f"acc_{i}_{f['target_id']}")
                o, nw = st.columns(2)
                o.markdown("**Before**")
                for bb in [x for x in base["beats"] if x["id"] in f["beat_ids"]]:
                    o.markdown(f"<div class='sp-oldline'>{html.escape(((bb.get('speaker') + ': ') if bb.get('speaker') else '') + bb['text'])}</div>", unsafe_allow_html=True)
                nw.markdown("**After**")
                for nb in f["new_beats"]:
                    nw.markdown(f"<div class='sp-new'>{html.escape(((nb.get('speaker') + ': ') if nb.get('speaker') else '🎬 ') + nb['text'])}"
                                f"{(' <i>' + html.escape(nb['scene_direction']) + '</i>') if nb.get('scene_direction') else ''}</div>", unsafe_allow_html=True)
                st.caption(f"Why: {f['why']}" + (f" · Issues: {'; '.join(f['safety']['issues'])}" if f.get("safety", {}).get("issues") else ""))
                if f.get("alternatives"):
                    st.caption(f"Chosen: **{f['strategy'].replace('_', ' ')}**, predicted attention {f['local_score']:.0f} in context "
                               f"(the original scored {f['local_score_before']:.0f}). Best safe candidate of {len(f['alternatives']) + 1}.")
                    with st.expander("Alternatives (not applied)"):
                        for alt in f["alternatives"]:
                            ok = alt["safety"]["ok"]
                            st.markdown(f"**{alt['strategy'].replace('_', ' ')}** · predicted {alt['score'] if alt['score'] is not None else 'n/a'} · "
                                        f"{'✓ safe' if ok else '⚠ ' + '; '.join(alt['safety']['issues'])}  \n_{alt['why']}_")
                            for nb in alt["new_beats"]:
                                st.markdown(f"<div class='sp-new'>{html.escape(((nb.get('speaker') + ': ') if nb.get('speaker') else '🎬 ') + nb['text'])}</div>", unsafe_allow_html=True)
                if take:
                    accepted.append(f)
        if ss["fixes"]:
            if st.button(f"✅ Apply {len(accepted)} accepted fix(es) & re-score", type="primary", disabled=not accepted):
                with st.spinner("Re-timing and re-scoring the patched script…"):
                    after = pipeline.apply_fixes(base, accepted, lib, settings)
                ss.update(before=base, result=after, level3=True)
                events.log_event("fixes_applied", base["meta"].get("hash"), {
                    "accepted": [{"technique": f["technique"], "target": f["target_id"]} for f in accepted],
                    "offered": len(ss["fixes"]), "retention_before": base["agg"]["headline"]["retention"],
                    "retention_after": after["agg"]["headline"]["retention"]})
                if after["agg"]["headline"]["retention"] > base["agg"]["headline"]["retention"]:
                    st.balloons()
                st.rerun()
        if ss["level3"] and ss["before"]:
            bef, aft = ss["before"], res
            st.markdown("#### Before → after (predicted)")
            cmp = aggregate.compare(bef["agg"], aft["agg"])
            cols = st.columns(5)
            for col, (k, lbl) in zip(cols, [("retention", "Retention"), ("completion", "Completion %"), ("hook", "Hook"),
                                             ("cliffhanger", "Cliffhanger"), ("unlock_p", "Unlock p")]):
                v = cmp[k]
                fmt = "{:.2f}" if k == "unlock_p" else "{:.0f}"
                col.metric(lbl, fmt.format(v["after"]), (("+" if v["delta"] >= 0 else "") + fmt.format(v["delta"])))
            if aft.get("panel") and bef.get("panel"):
                st.plotly_chart(charts.panel_vs_formula(aft, t, compare=bef), width="stretch", key="pv_fix")
                st.caption(f"Viewer panel retention: {bef['panel']['retention']:.0f} → {aft['panel']['retention']:.0f} (simulated viewers, not real people).")
            g1, g2 = st.columns(2)
            g1.plotly_chart(charts.survival(aft, t, compare=bef, title="% still watching: before vs after"), width="stretch")
            g2.plotly_chart(charts.attention_line(aft, t, compare=bef, band=False, title="Attention: before vs after"), width="stretch")
            st.plotly_chart(charts.heat_strip(bef, t, height=120, title="Before"), width="stretch", key="hs_before")
            st.plotly_chart(charts.heat_strip(aft, t, height=120, title="After"), width="stretch", key="hs_after")
            st.markdown("**Patched script** (edit freely, then re-analyse)")
            edited = st.text_area("patched", value=aft["meta"].get("script", ""), height=220, label_visibility="collapsed", key="patched_txt")
            p1, p2 = st.columns(2)
            p1.button("📝 Use this as my main script", on_click=use_script_from, args=("patched_txt",))
            if p2.button("↩️ Undo fixes"):
                ss.update(result=bef, before=None, level3=False, fixes=None)
                st.rerun()

# ============================================================================ 4. A/B
with tabs[3]:
    st.markdown("#### 🅰️🅱️ A/B test two openings (0–5s)")
    st.caption("Both openings are scored in front of the same episode body. The higher Hook Score wins; ties go to attention over 0–5s. "
               "Fits Magicroll's 'Multi-Hook Retention Testing', with a measured winner instead of just more variants.")
    weak_lines = read_sample("02_weak_english.txt").splitlines()
    strong_lines = read_sample("01_strong_english.txt").splitlines()
    a1, a2 = st.columns(2)
    op_a = a1.text_area("Opening A", "\n".join(weak_lines[2:5]), height=150, key="ab_a")
    op_b = a2.text_area("Opening B", "\n".join(strong_lines[2:5]), height=150, key="ab_b")
    use_rest = st.checkbox("Put both in front of my current script's body (else score the openings alone)", value=bool(ss["script"].strip()))
    rest = ""
    if use_rest and ss["script"].strip():
        rest = "\n".join(ss["script"].splitlines()[5:])
    if st.button("⚔️ Run the A/B test", type="primary"):
        with st.spinner("Scoring both openings…"):
            ss["ab"] = pipeline.ab_openings(op_a, op_b, rest, lib, settings)
    ab = ss["ab"]
    if ab:
        w, l = ab["winner"], ("B" if ab["winner"] == "A" else "A")
        wa, la = ab[w], ab[l]
        st.markdown(f"<div class='sp-win'>🏆 <b>Opening {w} wins</b>: Hook {wa['hook']:.0f} vs {la['hook']:.0f} · "
                    f"attention over 0–5s {wa['first5']:.0f} vs {la['first5']:.0f} · still watching at 0:05: "
                    f"{wa['r5']:.0f}% vs {la['r5']:.0f}%.<br>Biggest edges: "
                    + ", ".join(f"{DIM_LABEL[e['dimension']]} {e['winner']:.0f} vs {e['loser']:.0f}" for e in ab["edges"])
                    + f". <i>{html.escape(ab['reason'])}</i></div>", unsafe_allow_html=True)
        g1, g2 = st.columns(2)
        g1.plotly_chart(charts.gauge(ab["A"]["hook"], t, "Hook Score · A"), width="stretch", key="ga")
        g2.plotly_chart(charts.gauge(ab["B"]["hook"], t, "Hook Score · B"), width="stretch", key="gb")
        import plotly.graph_objects as go
        fig = go.Figure()
        for k, col in (("A", t["series_before"]), ("B", t["series_after"])):
            A = ab[k]["result"]["agg"]["A"][:12]
            fig.add_trace(go.Scatter(x=list(range(len(A))), y=A, name=f"Opening {k}", line=dict(color=col, width=3)))
        charts._layout(fig, t, 280, "Attention, first 12 seconds")
        fig.update_yaxes(range=[0, 100])
        st.plotly_chart(fig, width="stretch")

# ============================================================================ 5. series
with tabs[4]:
    st.markdown("#### 📺 Series scan: name the weakest episode")
    st.caption("Separate episodes with a line like `=== EPISODE 2 ===`. If you set where the paywall sits, we flag a weak episode right before it.")
    series_txt = st.text_area("Episodes", read_sample("04_series_3_episodes.txt"), height=240, key="series_txt")
    s1c, s2c = st.columns([1, 1])
    paywall = s1c.number_input("Paywall starts after episode", min_value=0, max_value=200, value=2,
                               help="0 = no paywall. Many apps keep roughly the first 8–13 episodes free; this demo uses 2.")
    if s2c.button("🔍 Scan the series", type="primary", width="stretch"):
        bar = st.progress(0.0)
        ss["series"] = pipeline.batch_scan(series_txt, lib, settings, paywall_after=paywall or None,
                                           progress=lambda i, n, nm: bar.progress(i / n, text=f"Scored {nm}"))
        bar.empty()
    sr = ss["series"]
    if sr and sr.get("skipped"):
        st.warning("Skipped (no dialogue or action found): " + "; ".join(sr["skipped"]), icon="📝")
    if sr and sr["rows"]:
        wk = sr["weakest"]
        st.markdown(f"<div class='sp-card sp-drop'>📉 <b>Weakest: {wk['name']}</b> · retention {wk['retention']:.0f}, "
                    f"cliffhanger {wk['cliffhanger']:.0f}, unlock p {wk['unlock_p']:.2f}"
                    + (f"<br>🔒 <b>{sr['paywall_flag']}</b>" if sr["paywall_flag"] else "") + "</div>", unsafe_allow_html=True)
        st.plotly_chart(charts.series_bars(sr["rows"], t, paywall=paywall + 1 if paywall else None), width="stretch")
        st.dataframe(pd.DataFrame([{k: r[k] for k in ("name", "retention", "completion", "hook", "cliffhanger", "unlock_p")} for r in sr["rows"]]),
                     hide_index=True, width="stretch")
        pick = st.selectbox("Open an episode", [r["name"] for r in sr["rows"]])
        row = next(r for r in sr["rows"] if r["name"] == pick)
        st.plotly_chart(charts.heat_strip(row["result"], t, height=130, title=f"{pick}: attention"), width="stretch", key="series_strip")
        st.button(f"Load {pick} into the main analyser", on_click=load_result, args=(row["result"],))

# ============================================================================ 6. tuner
with tabs[5]:
    if not res:
        need_result()
    else:
        st.markdown("#### 🎛 What-if tuner: move the model's assumptions, watch the curve react")
        st.caption("No AI call happens here. These are the priors in our formulas; the backtest is where they should be tuned. "
                   "Weights are re-normalised to sum to 1.")
        p = dict(settings["params"])
        cw = st.columns(6)
        for col, k in zip(cw, ["w_curiosity", "w_conflict", "w_emotion", "w_pace", "w_clarity", "w_hook"]):
            p[k] = col.slider(k.replace("w_", "").title(), 0.0, 0.5, float(p[k]), 0.01, key=f"tw_{k}")
        cz = st.columns(5)
        p["h0"] = cz[0].slider("h₀ base hazard /s", 0.004, 0.03, float(p["h0"]), 0.001, format="%.3f")
        p["open_mult"] = cz[1].slider("Opening ×", 1.0, 5.0, float(p["open_mult"]), 0.5)
        p["fatigue_window"] = cz[2].slider("Fatigue window (s)", 4.0, 30.0, float(p["fatigue_window"]), 1.0)
        p["loop_bonus"] = cz[3].slider("Curiosity per open question", 0.0, 10.0, float(p["loop_bonus"]), 1.0)
        p["dropoff_ratio"] = cz[4].slider("Drop-off threshold × median", 1.1, 3.0, float(p["dropoff_ratio"]), 0.1)
        tuned = pipeline.reaggregate(res, lib, p)
        default = pipeline.reaggregate(res, lib, aggregate.DEFAULT_PARAMS)
        m = st.columns(4)
        for col, k in zip(m, ["retention", "completion", "hook", "cliffhanger"]):
            col.metric(k.title(), f"{tuned['agg']['headline'][k]:.0f}", f"{tuned['agg']['headline'][k] - default['agg']['headline'][k]:+.1f} vs default")
        st.plotly_chart(charts.survival(tuned, t, compare=default, title="Default priors (dashed) vs your settings"), width="stretch")
        x1, x2 = st.columns(2)
        if x1.button("📌 Use these settings for all analyses"):
            ss["tuned"] = p
            ss["result"] = tuned
            st.rerun()
        if x2.button("↺ Reset to default priors"):
            ss["tuned"] = None
            for k in list(ss.keys()):
                if str(k).startswith("tw_"):
                    del ss[k]
            ss["result"] = default
            st.rerun()

# ============================================================================ 7. beat editor
with tabs[6]:
    if not res:
        need_result()
    else:
        st.markdown("#### ✍️ Beat editor: the writer has the final say")
        st.caption("Override any score (instant: maths only) or edit a line's text and re-score it with the judges. "
                   "Overrides are marked in the export so nobody mistakes them for model output.")
        agg = res["agg"]
        df = pd.DataFrame([{"#": b["id"], "time": f"{fmt_ts(b['start'])}–{fmt_ts(b['end'])}", "speaker": b.get("speaker", ""),
                            "type": b["type"], "text": b["text"],
                            **{DIM_LABEL[d]: int(res["scores"]["merged"][b["id"]][d]) for d in DIMS},
                            "patterns": ", ".join(agg["adjusted"][b["id"]].get("patterns", []))} for b in res["beats"]])
        ed = st.data_editor(df, hide_index=True, width="stretch", height=460, key="beat_ed",
                            disabled=["#", "time", "patterns"],
                            column_config={DIM_LABEL[d]: st.column_config.NumberColumn(min_value=0, max_value=100, step=1) for d in DIMS}
                            | {"type": st.column_config.SelectboxColumn(options=["dialogue", "action", "pause", "vo"]),
                               "text": st.column_config.TextColumn(width="large")})
        e1, e2 = st.columns(2)
        if e1.button("⚡ Apply score overrides (maths only)"):
            ov = {}
            for _, r in ed.iterrows():
                bid = int(r["#"])
                for d in DIMS:
                    if int(r[DIM_LABEL[d]]) != int(res["scores"]["merged"][bid][d]):
                        ov.setdefault(bid, {})[d] = int(r[DIM_LABEL[d]])
            if ov:
                events.log_event("override", res["meta"].get("hash"), {"overrides": {
                    str(b): {d: {"from": res["scores"]["merged"][b][d], "to": v} for d, v in dd.items()} for b, dd in ov.items()}})
                ss["result"] = pipeline.apply_overrides(res, lib, ov)
                ss["overrides"] = ov
                st.toast(f"Applied overrides on {len(ov)} beat(s)", icon="✍️")
                st.rerun()
            else:
                st.info("No score changed.")
        if e2.button("🔁 Re-score edited text with the judges"):
            new_raw = []
            for _, r in ed.iterrows():
                orig = next(b for b in res["beats"] if b["id"] == int(r["#"]))
                nb = {k: v for k, v in orig.items() if k not in ("start", "end", "duration", "timing")}
                nb.update(text=str(r["text"]), speaker=str(r["speaker"] or ""), type=str(r["type"]))
                new_raw.append(nb)
            with st.spinner("Re-scoring…"):
                ss["result"] = pipeline.analyze_beats(new_raw, lib, settings, dict(res["meta"]))
            st.rerun()
        if ss["overrides"]:
            st.caption("Active overrides: " + json.dumps(ss["overrides"]))

# ============================================================================ 8. doctor
with tabs[7]:
    if not res:
        need_result()
    else:
        st.markdown("#### 💬 Script Doctor: ask anything about this episode")
        st.caption("Answers cite beats, timestamps and pattern IDs from this analysis. Works offline with canned explanations; "
                   "with a key it becomes a full conversation (English, Hindi or Hinglish).")
        chips = ["Why do viewers leave at the worst drop-off?", "How do I make the hook stronger?",
                 f"What happens at {fmt_ts(res['agg']['dropoffs'][0]['start']) if res['agg']['dropoffs'] else '0:10'}?",
                 "Rewrite the ending as a sharper cliffhanger", "Explain the unlock prediction"]
        cols = st.columns(len(chips))
        clicked = None
        for col, ch in zip(cols, chips):
            if col.button(ch, key=f"chip_{ch}", width="stretch"):
                clicked = ch
        box = st.container(height=380)
        for m in ss["chat"]:
            box.chat_message(m["role"], avatar="🎬" if m["role"] == "assistant" else "✍️").markdown(m["content"])
        q = st.chat_input("Ask the Script Doctor…") or clicked
        if q:
            ss["chat"].append({"role": "user", "content": q})
            box.chat_message("user", avatar="✍️").markdown(q)
            with box.chat_message("assistant", avatar="🎬"):
                with st.spinner("Thinking…"):
                    ans, src = extras.doctor_reply(res, ss["chat"][:-1], q, lib.evidence)
                st.markdown(ans)
                if src == "offline":
                    st.caption("offline answer")
            ss["chat"].append({"role": "assistant", "content": ans})
        if ss["chat"] and st.button("🧹 Clear chat"):
            ss["chat"] = []
            st.rerun()

# ============================================================================ 9. library
with tabs[8]:
    st.markdown("#### 📚 Reference library: hidden identity & revenge micro-dramas")
    st.caption("One trope, several apps and languages: app full-movie uploads (English), Indian micro-drama compilations (Hindi), "
               "Hinglish web series, twist short films, and Tamil/Telugu versions. Same plot type everywhere makes the patterns sharper "
               "and lets us compare how the same reveal lands across languages.")
    stt = lib.stats
    m = st.columns(5)
    m[0].metric("Videos", stt["videos_total"])
    m[1].metric("Used for patterns", stt["videos_train"])
    m[2].metric("Held out (backtest)", stt["videos_held_out"])
    m[3].metric("Moments logged", stt["moments"])
    m[4].metric("Patterns", len(lib.patterns))
    st.caption("Method: hover each video's Most Replayed graph by hand (about 20 readings + top 3 peaks + 2 dips), watch 15s at each, write one line "
               "in our own words, tag the moment type, count across videos. Timestamped comments come from the official YouTube Data API "
               "(commentThreads.list); author names and channel IDs are dropped at ingestion. No scraping, no transcripts, no scores from views or likes.")
    u1, u2 = st.columns([2, 1])
    upl = u1.file_uploader("Upload your sheet export (CSV, same columns as the template)", type=["csv"], key="lib_up")
    if upl is not None:
        try:
            ss["lib_df"] = library.load_observations(upl)
            st.success(f"Loaded {len(ss['lib_df'])} moments for this session.")
            st.rerun()
        except Exception as e:  # noqa: BLE001
            st.error(f"Could not read that CSV: {e}")
    u2.download_button("⬇️ Sheet template (CSV)", (ROOT / "data" / "library_template.csv").read_bytes(), "library_template.csv",
                       width="stretch")
    if ss["lib_df"] is not None and u2.button("Back to the bundled library", width="stretch"):
        ss["lib_df"] = None
        st.rerun()
    st.plotly_chart(charts.moment_types_chart(lib.df, t), width="stretch")
    st.markdown("##### Patterns the scorer must follow")
    q = st.text_input("Filter patterns", placeholder="e.g. exposition, hook, P07")
    pc = st.columns(2)
    shown = [p for p in lib.patterns if not q or q.lower() in json.dumps(p).lower()]
    for i, p in enumerate(shown):
        ev = lib.evidence[p["id"]]
        pct = 100 * ev["x"] / ev["n"] if ev["n"] else 0
        col = t["high"] if p["direction"] == "peak" else t["low"]
        pc[i % 2].markdown(
            f"<div class='sp-card'><b>{p['id']}</b> <span class='sp-chip' style='border-color:{col}'>"
            f"{'▲ peak' if p['direction'] == 'peak' else '▼ dip'}</span> {' '.join(p['dimensions'])}"
            f"<h4 style='margin:6px 0'>{p['name']}</h4><div class='sp-bar'><i style='width:{pct}%;background:{col}'></i></div>"
            f"<div style='font-size:.85rem;margin-top:4px'>{ev['text']}"
            + (f" · e.g. {', '.join(ev['examples'])}" if ev["examples"] else "")
            + (f" · median {ev['comments_at_moments']:.0f} timestamp comments here vs {ev['comments_median_peaks']:.0f} at peaks" if ev["comments_at_moments"] is not None else "")
            + f"</div><div style='font-size:.82rem;color:{t['muted']};margin-top:6px'>Rule: {p['rule']}</div></div>", unsafe_allow_html=True)
    with st.expander("🗂 All logged moments"):
        st.dataframe(lib.df, hide_index=True, width="stretch")

# ============================================================================ 10. backtest
with tabs[9]:
    st.markdown("#### 🧪 Backtest: does the scorer agree with real replay curves?")
    st.caption("For each held-out video: 20 one-line segment descriptions in our own words (one per 5% of runtime) and the 20 Most Replayed "
               "readings we noted by hand. The tool scores the lines blind; we report Spearman rank correlation ρ with n. "
               "Small sample, eyeballed readings, replays not swipes, so the result is directional.")
    real_path = ROOT / "data" / "backtest_real.json"
    bundled = real_path if real_path.exists() else ROOT / "data" / "backtest_demo.json"
    up_bt = st.file_uploader("Upload backtest JSON (same shape as data/backtest_demo.json)", type=["json"], key="bt_up")
    bt_data = json.load(up_bt) if up_bt is not None else json.loads(bundled.read_text(encoding="utf-8"))
    if up_bt is None and not real_path.exists():
        st.markdown('<div class="sp-demo">🧪 Showing the <b>synthetic demo</b> backtest. Save your 3 real held-out videos as '
                    '<code>data/backtest_real.json</code> (or upload them here) for the real ρ.</div>', unsafe_allow_html=True)

    def score_lines(lines):
        return extras.score_segment_lines(lines, lib, settings)

    if st.button("▶️ Run backtest", type="primary"):
        with st.spinner("Scoring held-out segments blind…"):
            ss["bt"] = extras.backtest_segments(bt_data["videos"], score_lines)
    bt = ss["bt"]
    if bt:
        m = st.columns(4)
        m[0].metric("Pooled Spearman ρ", f"{bt['rho']:+.2f}")
        m[1].metric("n (segments)", bt["n"])
        m[2].metric("Videos", len(bt["per_video"]))
        m[3].metric("Permutation p", f"{bt['p_value']:.3f}" if bt["p_value"] is not None else "–")
        verdict = ("directional agreement" if bt["rho"] >= 0.3 else "weak agreement" if bt["rho"] > 0 else "no agreement: revisit rubric and patterns")
        st.markdown(f"<div class='sp-card'>On {len(bt['per_video'])} held-out videos, predicted attention ranks moments with "
                    f"<b>ρ = {bt['rho']:+.2f}</b> (n = {bt['n']}) against hand-noted Most Replayed curves: <b>{verdict}</b>. "
                    "Caveats: small n, eyeballed readings, Most Replayed measures rewatching on long-form video, not swiping.</div>",
                    unsafe_allow_html=True)
        st.plotly_chart(charts.backtest_scatter(bt, t), width="stretch")
        for v in bt["per_video"]:
            st.plotly_chart(charts.backtest_lines(v, t), width="stretch", key=f"btl_{v['video_id']}")
        st.download_button("⬇️ Backtest table (CSV, paste into Sheets)",
                           pd.DataFrame([{"video": v["video_id"], "segment": i + 1, "description": d, "predicted": round(p, 1), "observed": o}
                                         for v in bt["per_video"] for i, (d, p, o) in enumerate(zip(v["segments"], v["pred"], v["obs"]))]).to_csv(index=False),
                           "backtest.csv")
        st.caption("Check in Sheets: =CORREL(RANK(predicted range), RANK(observed range)).")

# ============================================================================ 11. credits
with tabs[10]:
    st.markdown("#### 💰 Credit Saver: what a pre-render check is worth")
    st.caption("Uses Magicroll's public pricing (24 credits = 1 finished minute; Spark $23/month for 200 credits; Flow $39 for 350). "
               "The share of episodes you'd otherwise re-render is your assumption, so this is illustrative, not a forecast.")
    k1, k2, k3, k4 = st.columns(4)
    dur = k1.number_input("Episode length (s)", 30, 300, int(res["agg"]["duration"]) if res else 90)
    eps = k2.number_input("Episodes per season", 1, 200, 80)
    plan = k3.selectbox("Plan", ["Spark ($23 / 200 cr)", "Flow ($39 / 350 cr)", "Custom"])
    share = k4.slider("Episodes re-rendered after a weak first cut", 0, 100, 30, 5, format="%d%%")
    price, credits = (23.0, 200) if plan.startswith("Spark") else (39.0, 350) if plan.startswith("Flow") else (30.0, 250)
    if plan == "Custom":
        cc1, cc2 = st.columns(2)
        price = cc1.number_input("Price per month ($)", 1.0, 5000.0, 30.0)
        credits = cc2.number_input("Credits per month", 10, 100000, 250)
    cr = extras.credit_calc(dur, eps, price, credits, 24, share / 100)
    m = st.columns(4)
    m[0].metric("Credits per episode", f"{cr['episode_credits']:.0f}")
    m[1].metric("Render cost per episode", f"${cr['episode_cost']:.2f}")
    m[2].metric("Season render cost", f"${cr['season_cost']:,.0f}")
    m[3].metric("Re-renders avoided", f"${cr['saved_cost']:,.0f}", f"{cr['saved_credits']:,.0f} credits")
    st.markdown("<div class='sp-card'>💡 <b>GTM wedge:</b> free swipe check on the first 3 episodes of a series (the ones used in ads), paid batch "
                "scans for the full season. Distribution: embedded in Magicroll's Magic Agent between <i>“get a script”</i> and "
                "<i>“approve the voiceover”</i>, so a weak beat is fixed before credits are spent. Buyers: AI micro-drama studios, Indian "
                "micro-drama apps and Magicroll's media-house customers.</div>", unsafe_allow_html=True)

# ============================================================================ 12. export
with tabs[11]:
    if not res:
        need_result()
    else:
        st.markdown("#### 📦 Export")
        cmpd = aggregate.compare(ss["before"]["agg"], res["agg"]) if (ss["level3"] and ss["before"]) else None
        md = extras.report_markdown(res, lib.evidence, ss["fixes"], cmpd)
        e = st.columns(4)
        e[0].download_button("📝 Writer's report (.md)", md, f"swipe_report_{res['meta'].get('hash')}.md", width="stretch")
        e[1].download_button("📈 Per-second curve (.csv)", extras.per_second_csv(res), "per_second.csv", width="stretch")
        e[2].download_button("🧱 Beats + scores (.json)", extras.beats_scores_json(res, ss["overrides"]), "beats_scores.json", width="stretch")
        e[3].download_button("🎞 Beat sheet for a video agent (concept)", extras.magic_agent_beatsheet(res), "beatsheet.json",
                             width="stretch")
        inc = st.checkbox("Include the raw script in the JSON report", value=False)
        st.download_button("🧾 Full report (.json): scores, reasons, curves, layers", views.build_report(res, include_script=inc),
                           f"swipe_report_{res['meta'].get('hash')}.json", width="stretch")
        with st.expander("Preview the report"):
            st.markdown(md)


# ============================================================================ deep dive (advanced layers)
with deep_tab:
    if not res:
        need_result()
    else:
        st.markdown("#### 🔬 Deep dive: the second opinion behind the numbers")
        st.markdown("<div class='sp-card'><b>Writer's summary: the 3 biggest fixes</b><ol style='margin:6px 0 0 0'>"
                    + "".join(f"<li>{html.escape(x)}</li>" for x in views.writer_summary(res)) + "</ol></div>", unsafe_allow_html=True)
        p = res.get("panel")
        if p:
            st.markdown("##### Simulated viewers")
            st.plotly_chart(charts.panel_vs_formula(res, t), width="stretch", key="pv_main")
            st.markdown(f"**{p['insight']}** {p['label']}")
            st.dataframe(pd.DataFrame([{"Viewer": v["persona_name"], "State": v["framing"], "Swiped at": v["swipe_label"], "Why": v["reason"]}
                                       for v in p["viewers"]]), hide_index=True, width="stretch")
        else:
            st.info("Simulated viewer panel is off or unavailable for this run.", icon="👥")
        ag = res.get("agreement")
        if ag and ag["percent"] is not None:
            st.markdown("##### Model agreement")
            st.progress(ag["percent"] / 100, text=f"{ag['percent']}% of beats: formula, viewer panel and judges agree")
            st.caption(ag["rule"])
        st.markdown("##### Emotion arc and open questions")
        c1, c2 = st.columns(2)
        c1.plotly_chart(charts.emotion_arc(views.emotion_arc(res), t), width="stretch", key="emo")
        qs = views.open_questions(res)
        if qs:
            c2.plotly_chart(charts.question_timeline(qs, res["agg"]["duration"], t), width="stretch", key="oq")
        else:
            c2.info("No open questions were raised in this episode.", icon="❔")
        st.markdown("##### Why this score")
        bid = st.selectbox("Beat", [b["id"] for b in res["beats"]], format_func=lambda i: next(
            f"#{b['id']} {fmt_ts(b['start'])} {b['text'][:60]}" for b in res["beats"] if b["id"] == i), key="why_beat")
        wd = views.why_drawer(res, lib, bid)
        w1, w2 = st.columns([1, 2])
        for k, v in wd["scores"].items():
            w1.markdown(f"<div class='dimrow'>{k}</div><div class='sp-bar'><i style='width:{v:.0f}%'></i></div><small>{v:.0f}</small>", unsafe_allow_html=True)
        w2.markdown(f"**Reason:** {html.escape(wd['reason'] or 'n/a')}")
        for pp in wd["patterns"]:
            w2.markdown(f"<span class='sp-ev'><b>{pp['id']}</b> {html.escape(pp['rule'])}</span><br><small>{html.escape(pp['evidence'])}"
                        f"{' · closest moment: ' + html.escape(pp['closest_moment']) if pp['closest_moment'] else ''}</small>", unsafe_allow_html=True)
        crit = wd["critic"]
        w2.markdown(f"**Verifier:** {'⚠ low confidence: ' + html.escape(crit['note']) if crit['low_confidence'] else '✓ passed'}")
        v = res.get("verification")
        if v:
            with st.expander(f"Verification details ({len(v['failed_first_pass'])} beat(s) failed the first pass, {len(v['rescored'])} re-scored)"):
                if v.get("note"):
                    st.caption(v["note"])
                for b_id, issues in v["failed_first_pass"].items():
                    st.markdown(f"- beat #{b_id}: {'; '.join(issues)} → " + ("re-scored ✓" if b_id in v["rescored"] else "kept, marked ⚠ low confidence"))
                for tl in v["timeline_issues"]:
                    st.markdown(f"- timeline: {tl}")
        if res["meta"].get("parser_corrections"):
            with st.expander(f"Parser corrections ({len(res['meta']['parser_corrections'])})"):
                for c in res["meta"]["parser_corrections"]:
                    st.markdown(f"- {c}")
        with st.expander("Layer status"):
            st.dataframe(pd.DataFrame([{"Layer": k, "OK": s["ok"], "Skipped": s["skipped"], "Seconds": s["seconds"],
                                        "Note": (s.get("error") or s.get("note") or "")[:120]} for k, s in res.get("layers", {}).items()]),
                         hide_index=True, width="stretch")

# ============================================================================ 13. how
# ============================================================================ 13. test lab
with tabs[12]:
    st.markdown("#### ✅ Test Lab: check the tool against scripts whose right answer we know")
    st.caption("Runs on the offline rule judge so results are identical every time, with no API spend. Every case also gets the universal "
               "checks (scores in range, reasons present, drop-offs ranked and explained). Add your own below, or drop a `.txt` into `cases/`.")
    if st.button("▶ Run all cases", type="primary", key="tl_run"):
        with st.spinner("Running the case library…"):
            ss["tl"] = cases.run_all(lib)
    tl = ss.get("tl")
    if tl:
        (st.success if tl["passed"] == tl["total"] else st.error)(f"{tl['passed']} of {tl['total']} checks passed")
        st.dataframe(pd.DataFrame([{"": "✅" if r["status"] == "PASS" else "❌", "case": r["name"], **{k: r["summary"].get(k) for k in (
            "language", "beats", "seconds", "retention", "hook", "cliffhanger", "unlock_band", "top_dropoff")}, "what it proves": r["why"]}
            for r in tl["runs"]]), hide_index=True, width="stretch")
        if tl["comparisons"]:
            st.markdown("**Head-to-head checks** (one script must beat another)")
            st.dataframe(pd.DataFrame([{"": "✅" if c["ok"] else "❌", "check": c["check"], "values": c["detail"], "why": c["why"]}
                                       for c in tl["comparisons"]]), hide_index=True, width="stretch")
        for r in [r for r in tl["runs"] if r["status"] != "PASS"]:
            with st.expander(f"❌ {r['name']}: failed checks", expanded=True):
                for c in r["checks"]:
                    if not c["ok"]:
                        st.markdown(f"- {c['check']}  ·  `{c['detail']}`")

    st.divider()
    st.markdown("##### Add your own case")
    st.caption("Upload a `.txt` script. Optionally add a `.json` with the same name holding what you expect (see `engine/cases.py` for the format). "
               "Without it you still get the universal checks, plus a starter expectations file to download and edit.")
    ups = st.file_uploader("Script (.txt) and optional expectations (.json)", type=["txt", "json"], accept_multiple_files=True, key="tl_up")
    scripts = {Path(u.name).stem: u.getvalue().decode("utf-8", "replace") for u in ups or [] if u.name.endswith(".txt")}
    exps = {Path(u.name).stem: json.loads(u.getvalue().decode("utf-8", "replace") or "{}") for u in ups or [] if u.name.endswith(".json")}
    for name, text in scripts.items():
        r = cases.run_case({"name": name, "script": text, "expect": exps.get(name, {})}, lib)
        st.markdown(f"**{'✅' if r['status'] == 'PASS' else '❌'} {name}**" + (f" · {r['summary']['retention']:.0f} retention · hook {r['summary']['hook']:.0f} · "
                    f"cliffhanger {r['summary']['cliffhanger']:.0f} · unlock {r['summary']['unlock_band']}" if r["summary"] else ""))
        st.dataframe(pd.DataFrame([{"": "✅" if c["ok"] else "❌", "check": c["check"], "detail": c["detail"]} for c in r["checks"]]),
                     hide_index=True, width="stretch")
        st.download_button("⬇️ Starter expectations (.json)", json.dumps(cases.starter_expectations(r["summary"]), indent=1, ensure_ascii=False),
                           f"{name}.json", key=f"tl_dl_{name}")

# ============================================================================ 14. how
with tabs[13]:
    st.markdown("#### ℹ️ How the score is made")
    st.graphviz_chart(f"""
digraph G {{ rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" fontname="Inter" fontsize=11
  fillcolor="{t['panel2']}" color="{t['border']}" fontcolor="{t['text']}"]; edge [color="{t['muted']}"];
  S [label="Script paste\\n(EN / HI / Hinglish)"]; P [label="① PARSE (LLM)\\nbeats JSON"]; T [label="② TIME (code)\\n4 syll/s + allowances"];
  R [label="③ RETRIEVE\\npatterns + x of N"]; J [label="④ SCORE\\nLLM judges + rule judge\\npattern caps/floors in code"];
  A [label="⑤ AGGREGATE (code)\\nA(t) → h(t) → R(t)"]; F [label="⑥ FIX (LLM)\\nrewrite flagged beats\\n+ safety pass"];
  O [label="⑦ OUTPUT\\nheatmap · drop-offs · scores"]; W [label="Writer decides\\naccept / override" fillcolor="{t['accent']}" fontcolor="white"];
  L [label="Reference library\\n(hand-noted Most Replayed\\n+ API comments)" shape=cylinder];
  S->P->T->J->A->O->W; L->R->J; O->F->T; W->F [style=dashed]; }}""")
    st.markdown("**Attention per second** (code)")
    st.latex(r"A(t)=0.25\,Cur+0.20\,Conf+0.20\,Emo+0.15\,Pace+0.10\,Clar+0.10\,Hook \qquad (t<3s:\;0.6\,Hook+0.4\,A)")
    st.latex(r"F(t)=\min\!\left(1,\tfrac{\text{since\_new}(t)}{12}\right)\quad Cur \mathrel{+}= \min(15,\,5\cdot\text{open\_loops})\;(-5 \text{ if a question closes and none opens})")
    st.latex(r"h(t)=h_0\,e^{-(A(t)-50)/25}\,(1+F(t))\;(\times3\text{ for }t<3s),\quad R(t)=\prod_{s\le t}\big(1-h(s)\big)")
    st.latex(r"\text{Cliff}=0.4\,Cur+0.3\,\text{Open}_{norm}+0.2\,Emo+0.1\,\text{Cut};\quad \text{Unlock}=\sigma(-4+0.05\,\text{Cliff}+0.03\,\text{Ret})")
    st.markdown("**Rubric anchors (LLM judges)**")
    st.markdown(score.RUBRIC)
    st.markdown("""
**Honesty and compliance**
- Constants (h₀ = 0.012/s, weights, 12s fatigue, ×3 opening) are **priors**, tuned only against the backtest.
- Most Replayed is read **by hand**: there's no API for it and scraping breaks the rules. No third-party transcripts; every library line is our own paraphrase.
- YouTube Data API is used for two things only: `videos.list` (is it long-form and official?) and `commentThreads.list` (timestamped comments, text and date only; author fields dropped). No scores from views or likes.
- Script, beat and rewrite text are never stored (in-memory hash cache only). Anonymous signals (hash, scores, fired patterns, accepted fixes, overrides) are logged to a database to improve the scorer. Rewrites are original, ban stereotypes, explicit content and glorified violence, and pass a second safety check.
- Changes vs the original plan: (1) drop-offs exclude 0–3s, because the ×3 opening hazard would always flag it, and also catch absolute attention < 40, so a uniformly weak script still shows its worst windows; (2) judges score Curiosity for the beat itself and code adds the open-question bonus, so it isn't counted twice; (3) pattern caps/floors are enforced in code after every judge.
""")
    st.markdown(f"<div class='sp-disclaimer'>⚠️ <b>{DISCLAIMER}</b></div>", unsafe_allow_html=True)
