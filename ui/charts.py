"""Plotly figures. One y-axis per chart, recessive grid, hover on every mark, text in text colours."""
from __future__ import annotations

import plotly.graph_objects as go

from engine.aggregate import DIM_LABEL, DIMS
from engine.timing import fmt_ts

from .theme import attention_colorscale


def _layout(fig, t, height=260, title=None, **kw):
    fig.update_layout(
        template=t["template"], height=height, margin=dict(l=10, r=10, t=40 if title else 12, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=t["plot_bg"],
        font=dict(family="Inter, sans-serif", color=t["text"], size=12),
        title=dict(text=title, font=dict(family="Space Grotesk", size=15, color=t["text"]), x=0.01) if title else None,
        hoverlabel=dict(bgcolor=t["panel2"], bordercolor=t["border"], font=dict(color=t["text"])),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, bgcolor="rgba(0,0,0,0)"),
        **kw,
    )
    fig.update_xaxes(gridcolor=t["grid"], zeroline=False, linecolor=t["border"])
    fig.update_yaxes(gridcolor=t["grid"], zeroline=False, linecolor=t["border"])
    return fig


def _hover_text(res, sec):
    agg, beats = res["agg"], res["beats"]
    b = beats[agg["beat_index"][sec]]
    who = (b.get("speaker") + ": ") if b.get("speaker") else ("[" + b["type"] + "] ")
    txt = (who + b["text"])[:90]
    return (f"<b>{fmt_ts(sec)}</b> · beat #{b['id']}<br>{txt}<br>Attention <b>{agg['A'][sec]:.0f}</b> · "
            f"still watching <b>{100 * agg['R'][sec]:.0f}%</b>")


def heat_strip(res, t, height=150, selected=None, title="Second-by-second attention (click a second)"):
    agg = res["agg"]
    xs = agg["seconds"]
    cols = agg["A"]
    fig = go.Figure(go.Bar(
        x=xs, y=[1] * len(xs), marker=dict(color=cols, colorscale=attention_colorscale(t), cmin=0, cmax=100,
                                           line=dict(width=1, color=t["plot_bg"]),
                                           colorbar=dict(title="A(t)", thickness=10, len=0.9, tickvals=[0, 50, 100])),
        hovertext=[_hover_text(res, s) for s in xs], hoverinfo="text", width=1.0, name="attention",
    ))
    for d in agg["dropoffs"]:
        fig.add_vrect(x0=d["start"] - 0.5, x1=d["end"] - 0.5, line=dict(color=t["low"], width=2, dash="dot"),
                      fillcolor="rgba(0,0,0,0)", annotation_text=f"⚠ {d['rank']}", annotation_position="top left",
                      annotation_font=dict(color=t["text"], size=11))
    if selected is not None:
        fig.add_vline(x=selected, line=dict(color=t["accent"], width=3))
    _layout(fig, t, height, title, bargap=0, showlegend=False)
    fig.update_yaxes(visible=False, range=[0, 1.25])
    fig.update_xaxes(tickvals=list(range(0, len(xs), 5)), ticktext=[fmt_ts(s) for s in range(0, len(xs), 5)], range=[-0.5, len(xs) - 0.5])
    return fig


def dims_grid(res, t, height=260):
    agg, beats = res["agg"], res["beats"]
    z, hover = [], []
    for d in DIMS:
        row, hrow = [], []
        for s in agg["seconds"]:
            b = beats[agg["beat_index"][s]]
            v = agg["adjusted"][b["id"]][d]
            row.append(v)
            hrow.append(f"{DIM_LABEL[d]} <b>{v:.0f}</b> at {fmt_ts(s)} · beat #{b['id']}")
        z.append(row)
        hover.append(hrow)
    fig = go.Figure(go.Heatmap(z=z, x=agg["seconds"], y=[DIM_LABEL[d] for d in DIMS], colorscale=attention_colorscale(t),
                               zmin=0, zmax=100, hovertext=hover, hoverinfo="text", xgap=1, ygap=2, showscale=False))
    _layout(fig, t, height, "Six dimensions over time")
    fig.update_xaxes(tickvals=list(range(0, len(agg["seconds"]), 5)), ticktext=[fmt_ts(s) for s in range(0, len(agg["seconds"]), 5)])
    return fig


def survival(res, t, compare=None, height=330, title="% still watching (predicted)"):
    agg = res["agg"]
    xs = agg["seconds"]
    fig = go.Figure()
    if compare is not None:
        c = compare["agg"]
        fig.add_trace(go.Scatter(x=c["seconds"], y=[100 * r for r in c["R"]], mode="lines", name="Before",
                                 line=dict(color=t["series_before"], width=2, dash="dash"),
                                 hovertemplate="Before %{x}s: %{y:.0f}%<extra></extra>"))
    fig.add_trace(go.Scatter(x=xs, y=[100 * r for r in agg["R"]], mode="lines", name="After" if compare else "Still watching",
                             line=dict(color=t["series_after"], width=3), fill="tozeroy",
                             fillcolor=t["series_after"] + "22",
                             hovertext=[_hover_text(res, s) for s in xs], hoverinfo="text"))
    for d in agg["dropoffs"]:
        y = 100 * agg["R"][min(d["end"] - 1, len(xs) - 1)]
        fig.add_trace(go.Scatter(x=[d["start"]], y=[100 * agg["R"][d["start"]]], mode="markers+text",
                                 marker=dict(size=13, color=t["low"], line=dict(width=2, color=t["plot_bg"]), symbol="triangle-down"),
                                 text=[f"⚠{d['rank']}"], textposition="top center", textfont=dict(color=t["text"]),
                                 hovertext=f"Drop-off {d['label']}: −{d['viewers_lost']:.1f} pts<br>{', '.join(d['weak_dims'])}",
                                 hoverinfo="text", showlegend=False))
        del y
    _layout(fig, t, height, title, showlegend=compare is not None)
    fig.update_yaxes(range=[0, 102], ticksuffix="%")
    fig.update_xaxes(tickvals=list(range(0, len(xs), 5)), ticktext=[fmt_ts(s) for s in range(0, len(xs), 5)])
    return fig


def attention_line(res, t, compare=None, height=300, band=True, title="Attention A(t) with judge confidence band"):
    agg = res["agg"]
    xs = agg["seconds"]
    fig = go.Figure()
    if band and agg["A_lo"] != agg["A_hi"]:
        fig.add_trace(go.Scatter(x=xs + xs[::-1], y=agg["A_hi"] + agg["A_lo"][::-1], fill="toself",
                                 fillcolor=t["series_after"] + "26", line=dict(width=0), hoverinfo="skip",
                                 name="Judge range (min–max)"))
    if compare is not None:
        c = compare["agg"]
        fig.add_trace(go.Scatter(x=c["seconds"], y=c["A"], mode="lines", name="Before",
                                 line=dict(color=t["series_before"], width=2, dash="dash")))
    fig.add_trace(go.Scatter(x=xs, y=agg["A"], mode="lines", name="After" if compare else "Attention (median)",
                             line=dict(color=t["series_after"], width=2.5),
                             hovertext=[_hover_text(res, s) for s in xs], hoverinfo="text"))
    fig.add_hline(y=50, line=dict(color=t["muted"], width=1, dash="dot"), annotation_text="neutral (h = h₀)",
                  annotation_font=dict(color=t["muted"], size=10))
    _layout(fig, t, height, title)
    fig.update_yaxes(range=[0, 100])
    fig.update_xaxes(tickvals=list(range(0, len(xs), 5)), ticktext=[fmt_ts(s) for s in range(0, len(xs), 5)])
    return fig


def radar(scores: dict, t, lo=None, hi=None, height=300):
    cats = [DIM_LABEL[d] for d in DIMS]
    fig = go.Figure()
    if lo and hi:
        fig.add_trace(go.Scatterpolar(r=[hi[d] for d in DIMS] + [hi[DIMS[0]]], theta=cats + [cats[0]], fill="toself",
                                      fillcolor=t["series_after"] + "18", line=dict(width=0), name="judge max", hoverinfo="skip"))
    fig.add_trace(go.Scatterpolar(r=[scores[d] for d in DIMS] + [scores[DIMS[0]]], theta=cats + [cats[0]], fill="toself",
                                  fillcolor=t["accent"] + "40", line=dict(color=t["accent"], width=2), name="score",
                                  hovertemplate="%{theta}: %{r:.0f}<extra></extra>"))
    _layout(fig, t, height, showlegend=False)
    fig.update_layout(polar=dict(bgcolor=t["plot_bg"], radialaxis=dict(range=[0, 100], gridcolor=t["grid"], tickfont=dict(size=9)),
                                 angularaxis=dict(gridcolor=t["grid"])))
    return fig


def gauge(value, t, title, suffix="", height=190):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value, number=dict(suffix=suffix, font=dict(family="Space Grotesk", size=34, color=t["text"])),
        title=dict(text=title, font=dict(size=13, color=t["muted"])),
        gauge=dict(axis=dict(range=[0, 100], tickcolor=t["muted"]), bar=dict(color=t["accent"], thickness=0.3),
                   bgcolor=t["panel2"], borderwidth=0,
                   steps=[dict(range=[0, 40], color=t["low"] + "40"), dict(range=[40, 60], color=t["mid"] + "80"),
                          dict(range=[60, 100], color=t["high"] + "40")]),
    ))
    return _layout(fig, t, height)


def judges_compare(res, t, height=300):
    pj = res["scores"]["per_judge"]
    beats = res["beats"]
    fig = go.Figure()
    palette = [t["series_after"], t["series_before"], "#00a888", "#9887ef"]
    from engine.aggregate import _attention, adjusted_scores
    p = res["agg"]["params"]
    for i, (j, js) in enumerate(pj.items()):
        adj, _ = adjusted_scores(beats, js, p)
        ys = [_attention(adj[b["id"]], p, b["start"]) for b in beats]
        fig.add_trace(go.Scatter(x=[b["id"] for b in beats], y=ys, mode="lines+markers", name=j,
                                 line=dict(width=2, color=palette[i % 4]), marker=dict(size=8),
                                 hovertemplate=f"{j} · beat %{{x}}: %{{y:.0f}}<extra></extra>"))
    _layout(fig, t, height, "Attention per beat, by judge (where they disagree = lower confidence)")
    fig.update_xaxes(title="beat #")
    fig.update_yaxes(range=[0, 100])
    return fig


def series_bars(rows, t, height=320, weakest=None, paywall=None):
    names = [r["name"] for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=names, y=[r["retention"] for r in rows], name="Retention", marker_color=t["series_after"],
                         text=[f"{r['retention']:.0f}" for r in rows], textposition="outside"))
    fig.add_trace(go.Bar(x=names, y=[r["cliffhanger"] for r in rows], name="Cliffhanger", marker_color="#00a888",
                         text=[f"{r['cliffhanger']:.0f}" for r in rows], textposition="outside"))
    if paywall and paywall <= len(rows):
        fig.add_vline(x=paywall - 0.5, line=dict(color=t["warn"], width=2, dash="dash"),
                      annotation_text="🔒 paywall", annotation_font=dict(color=t["text"]))
    _layout(fig, t, height, "Episodes: predicted retention and cliffhanger (0–100)", barmode="group", bargap=0.3)
    fig.update_yaxes(range=[0, 110])
    return fig


def backtest_scatter(bt, t, height=340):
    fig = go.Figure()
    palette = [t["series_after"], t["series_before"], "#00a888", "#9887ef"]
    for i, v in enumerate(bt["per_video"]):
        fig.add_trace(go.Scatter(x=v["pred"], y=v["obs"], mode="markers", name=f"{v['video_id']} (ρ={v['rho']})",
                                 marker=dict(size=10, color=palette[i % 4], line=dict(width=2, color=t["plot_bg"])),
                                 hovertext=v["segments"], hovertemplate="%{hovertext}<br>pred %{x:.0f} · observed %{y:.2f}<extra></extra>"))
    _layout(fig, t, height, f"Predicted attention vs hand-noted Most Replayed intensity (pooled ρ = {bt['rho']}, n = {bt['n']})")
    fig.update_xaxes(title="predicted attention (0–100)")
    fig.update_yaxes(title="Most Replayed intensity (0–1)")
    return fig


def backtest_lines(v, t, height=260):
    fig = go.Figure()
    xs = list(range(1, len(v["obs"]) + 1))
    pmin, pmax = min(v["pred"]), max(v["pred"])
    norm = [(p - pmin) / (pmax - pmin) if pmax > pmin else 0.5 for p in v["pred"]]
    fig.add_trace(go.Scatter(x=xs, y=v["obs"], name="Most Replayed (hand-noted)", line=dict(color=t["series_before"], width=2)))
    fig.add_trace(go.Scatter(x=xs, y=norm, name="Predicted (rescaled 0–1)", line=dict(color=t["series_after"], width=2, dash="dash"),
                             hovertext=v["segments"], hoverinfo="text+y"))
    _layout(fig, t, height, f"{v['video_id']}: shape match by segment (ρ = {v['rho']})")
    fig.update_xaxes(title="segment (5% of runtime each)")
    fig.update_yaxes(range=[0, 1.05])
    return fig


def moment_types_chart(df, t, height=320):
    train = df[~df["held_out"]]
    g = train.groupby(["moment_type", "peak_dip"])["video_id"].nunique().unstack(fill_value=0)
    for c in ("peak", "dip"):
        if c not in g.columns:
            g[c] = 0
    g = g.sort_values("peak", ascending=True)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=g.index, x=g["peak"], orientation="h", name="Peaks", marker_color=t["series_after"]))
    fig.add_trace(go.Bar(y=g.index, x=g["dip"], orientation="h", name="Dips", marker_color=t["low"]))
    _layout(fig, t, height, "Moment types: number of reference videos where each peaked or dipped", barmode="group")
    fig.update_xaxes(title="videos")
    return fig


# --------------------------------------------------------------------------- advanced layers
def panel_vs_formula(res, t, compare=None, height=320):
    """Two independent curves on one chart: our formula's survival and the simulated-viewer panel."""
    agg, p = res["agg"], res.get("panel")
    xs = agg["seconds"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=[100 * r for r in agg["R"]], mode="lines", name="Formula (hazard model)",
                             line=dict(color=t["series_after"], width=3), hovertemplate="Formula %{x}s: %{y:.0f}%<extra></extra>"))
    if p:
        fig.add_trace(go.Scatter(x=xs, y=[100 * v for v in p["curve"]], mode="lines", name="Viewer panel (simulated)", line_shape="hv",
                                 line=dict(color=t["accent2"], width=3, dash="dot"), hovertemplate="Panel %{x}s: %{y:.0f}%<extra></extra>"))
    if compare is not None and compare.get("panel"):
        fig.add_trace(go.Scatter(x=compare["agg"]["seconds"], y=[100 * v for v in compare["panel"]["curve"]], mode="lines", name="Panel before",
                                 line_shape="hv", line=dict(color=t["series_before"], width=2, dash="dash")))
    _layout(fig, t, height, "% still watching: formula vs simulated viewers", showlegend=True)
    fig.update_yaxes(range=[0, 102], ticksuffix="%")
    fig.update_xaxes(title="seconds")
    return fig


def emotion_arc(arc, t, height=240):
    fig = go.Figure(go.Scatter(x=arc["seconds"], y=arc["emotion"], mode="lines", line=dict(color=t["accent"], width=3, shape="spline"),
                               fill="tozeroy", fillcolor=t["accent"] + "22", hovertemplate="%{x}s: Emotion %{y:.0f}<extra></extra>"))
    _layout(fig, t, height, "Emotion arc (score per second)", showlegend=False)
    fig.update_yaxes(range=[0, 100])
    fig.update_xaxes(title="seconds")
    return fig


def question_timeline(qs, duration, t, height=None):
    fig = go.Figure()
    for i, q in enumerate(qs):
        col = t["low"] if q["still_open"] else t["series_after"]
        fig.add_trace(go.Bar(y=[f"{q['id']} {q['question'][:34]}"], x=[q["close"] - q["open"]], base=[q["open"]], orientation="h",
                             marker=dict(color=col), showlegend=False,
                             hovertext=f"{q['question']}<br>opens {q['open_label']} → {'still open at the end' if q['still_open'] else 'closes ' + q['close_label']}",
                             hoverinfo="text"))
    _layout(fig, t, height or max(160, 46 * len(qs) + 70), "Open questions (red = never answered: this drives the cliffhanger)", showlegend=False)
    fig.update_xaxes(range=[0, duration], title="seconds")
    fig.update_yaxes(autorange="reversed")
    return fig


# --------------------------------------------------------------------------- dashboard widgets
def dim_bars(res, t, height=260):
    """Average of each dimension over the episode: where the script is strong or weak at a glance."""
    from engine.aggregate import DIM_LABEL, DIMS
    adj = res["agg"]["adjusted"]
    vals = [sum(adj[b["id"]][d] for b in res["beats"]) / len(res["beats"]) for d in DIMS]
    cols = [t["high"] if v >= 65 else t["accent2"] if v >= 45 else t["low"] for v in vals]
    fig = go.Figure(go.Bar(x=vals, y=[DIM_LABEL[d] for d in DIMS], orientation="h", marker=dict(color=cols), text=[f"{v:.0f}" for v in vals],
                           textposition="outside", hovertemplate="%{y}: %{x:.0f}<extra></extra>"))
    _layout(fig, t, height, "Strengths and weak spots (average)", showlegend=False)
    fig.update_xaxes(range=[0, 105], showgrid=False, visible=False)
    fig.update_yaxes(autorange="reversed")
    return fig


def dropoff_bars(res, t, height=260):
    ds = res["agg"]["dropoffs"]
    fig = go.Figure(go.Bar(x=[d["label"] for d in ds], y=[d["viewers_lost"] for d in ds], marker=dict(color=t["low"]),
                           text=[f"−{d['viewers_lost']:.0f}" for d in ds], textposition="outside",
                           hovertemplate="%{x}: %{y:.1f} pts of audience lost<extra></extra>"))
    _layout(fig, t, height, "Audience lost per drop-off (pts)", showlegend=False)
    fig.update_yaxes(visible=False)
    return fig


def donut(pct, label, t, height=220):
    col = t["high"] if pct >= 70 else t["accent2"] if pct >= 45 else t["low"]
    fig = go.Figure(go.Pie(values=[pct, 100 - pct], hole=0.72, sort=False, marker=dict(colors=[col, t["panel2"]]), textinfo="none", hoverinfo="skip"))
    _layout(fig, t, height, label, showlegend=False)
    fig.add_annotation(text=f"<b>{pct:.0f}%</b>", showarrow=False, font=dict(size=26, color=t["text"]))
    return fig
