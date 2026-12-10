"""'Viewer simulator': a 9:16 phone that plays the script as timed captions while the predicted
attention, % still watching and swipe risk animate beside it. Pure client-side JS (no reruns)."""
from __future__ import annotations

import json

from engine.aggregate import DIM_LABEL, DIMS


def player_html(res: dict, t: dict, height: int = 700) -> str:
    agg, beats = res["agg"], res["beats"]
    data = {
        "A": agg["A"], "R": agg["R"], "h": agg["h"], "idx": agg["beat_index"],
        "beats": [{"id": b["id"], "s": b["start"], "e": b["end"], "type": b["type"], "who": b.get("speaker") or "",
                   "text": b["text"], "sd": b.get("scene_direction") or "", "rw": bool(b.get("rewritten")),
                   "dims": {DIM_LABEL[d]: round(agg["adjusted"][b["id"]][d]) for d in DIMS},
                   "pats": agg["adjusted"][b["id"]].get("patterns", [])[:4]} for b in beats],
        "drops": [{"s": d["start"], "e": d["end"], "rank": d["rank"], "label": d["label"], "lost": d["viewers_lost"],
                   "weak": d["weak_dims"], "pats": [p["id"] for p in d["patterns"]]} for d in agg["dropoffs"]],
        "dur": agg["duration"],
        "c": {k: t[k] for k in ("bg", "panel", "panel2", "border", "text", "muted", "accent", "accent2", "low", "mid", "high")},
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")  # keep </script> out of the payload
    return f"""
<div id="sp-root">
<style>
#sp-root {{ font-family: Inter, system-ui, sans-serif; color: {t['text']}; display:flex; gap:22px; align-items:flex-start; flex-wrap:wrap; }}
#sp-root * {{ box-sizing: border-box; }}
.phone {{ width: 330px; height: 620px; border-radius: 44px; padding: 12px; background: #050506; position: relative;
  box-shadow: 0 0 0 2px {t['border']}, 0 30px 60px rgba(0,0,0,.45); flex: 0 0 auto; }}
.screen {{ width:100%; height:100%; border-radius: 34px; overflow:hidden; position:relative; background:#111; transition: background .4s ease; }}
.notch {{ position:absolute; top:10px; left:50%; transform:translateX(-50%); width:110px; height:24px; background:#050506; border-radius:14px; z-index:5; }}
.prog {{ position:absolute; top:44px; left:14px; right:14px; height:6px; display:flex; gap:1px; z-index:4; cursor:pointer; }}
.prog i {{ flex:1; border-radius:2px; opacity:.45; }}
.prog i.past {{ opacity:1; }}
.cap {{ position:absolute; left:16px; right:62px; bottom:120px; z-index:4; }}
.who {{ font-weight:700; font-size:13px; letter-spacing:.06em; text-transform:uppercase; color:#fff; opacity:.85; margin-bottom:6px; }}
.line {{ font-family: 'Space Grotesk', Inter, sans-serif; font-size: 21px; line-height:1.3; color:#fff; font-weight:600;
  text-shadow: 0 2px 12px rgba(0,0,0,.6); }}
.line.action {{ font-style: italic; font-weight:500; font-size:17px; opacity:.92; }}
.sd {{ font-size:13px; color:#ddd; font-style:italic; margin-top:6px; }}
.rw {{ display:inline-block; font-size:10px; background:{t['high']}; color:#fff; padding:1px 6px; border-radius:6px; margin-left:6px; }}
.rail {{ position:absolute; right:12px; bottom:120px; width:36px; height:250px; z-index:4; display:flex; flex-direction:column; align-items:center; gap:8px; }}
.meter {{ width:12px; flex:1; border-radius:8px; background:rgba(255,255,255,.15); position:relative; overflow:hidden; }}
.meter > b {{ position:absolute; bottom:0; left:0; right:0; border-radius:8px; transition: height .25s ease, background .25s ease; }}
.rail small {{ font-size:10px; color:#eee; }}
.eye {{ position:absolute; left:16px; bottom:30px; z-index:4; color:#fff; }}
.eye .big {{ font-family:'Space Grotesk',sans-serif; font-size:40px; font-weight:700; line-height:1; }}
.eye .lbl {{ font-size:12px; opacity:.8; }}
.ts {{ position:absolute; right:16px; bottom:34px; z-index:4; color:#fff; font-family: 'JetBrains Mono', monospace; font-size:14px; opacity:.9; }}
.toast {{ position:absolute; top:62px; left:14px; right:14px; z-index:6; background: {t['low']}; color:#fff; border-radius:14px;
  padding:9px 12px; font-size:13px; font-weight:600; transform: translateY(-20px); opacity:0; transition: all .25s ease; }}
.toast.show {{ transform: translateY(0); opacity:1; }}
.swipe {{ position:absolute; left:0; right:0; bottom:84px; text-align:center; z-index:4; color:#fff; font-size:12px; opacity:.0; transition: opacity .3s; }}
.swipe span {{ display:inline-block; animation: up 1s infinite; }}
@keyframes up {{ 0% {{ transform: translateY(6px); opacity:.2 }} 60% {{ transform: translateY(-8px); opacity:1 }} 100% {{ transform: translateY(-14px); opacity:0 }} }}
.ghost {{ position:absolute; bottom:90px; font-size:18px; z-index:3; animation: float 1.6s ease-out forwards; pointer-events:none; }}
@keyframes float {{ from {{ transform: translateY(0); opacity:1 }} to {{ transform: translateY(-260px); opacity:0 }} }}
.grain {{ position:absolute; inset:0; background: radial-gradient(500px 300px at 50% 20%, rgba(255,255,255,.10), transparent 60%),
  linear-gradient(180deg, rgba(0,0,0,.15), rgba(0,0,0,.65)); z-index:2; }}
.side {{ flex: 1 1 360px; min-width: 320px; }}
.panel {{ background:{t['panel']}; border:1px solid {t['border']}; border-radius:18px; padding:14px 16px; margin-bottom:12px; }}
.panel h5 {{ margin:0 0 8px 0; font-family:'Space Grotesk',sans-serif; font-size:15px; color:{t['text']}; }}
.ctrl {{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; }}
.btn {{ border:1px solid {t['border']}; background:{t['panel2']}; color:{t['text']}; border-radius:12px; padding:8px 14px; font-weight:600; cursor:pointer; font-size:13px; }}
.btn:hover {{ border-color:{t['accent']}; color:{t['accent']}; }}
.btn.on {{ background: linear-gradient(90deg, {t['accent']}, {t['accent2']}); color:#fff; border:none; }}
input[type=range] {{ width:100%; accent-color:{t['accent']}; }}
.dimrow {{ display:flex; align-items:center; gap:8px; font-size:12px; margin:4px 0; color:{t['text']}; }}
.dimrow span:first-child {{ width:70px; color:{t['muted']}; }}
.dimrow .bar {{ flex:1; height:8px; border-radius:6px; background:{t['panel2']}; border:1px solid {t['border']}; overflow:hidden; }}
.dimrow .bar b {{ display:block; height:100%; transition: width .25s ease, background .25s; }}
.dimrow span:last-child {{ width:28px; text-align:right; font-weight:700; }}
.drop {{ display:flex; justify-content:space-between; gap:8px; padding:8px 10px; border-radius:12px; border:1px solid {t['border']};
  margin:6px 0; cursor:pointer; font-size:13px; background:{t['panel2']}; }}
.drop:hover {{ border-color:{t['low']}; }}
.drop.active {{ border-color:{t['low']}; box-shadow: 0 0 0 2px {t['low']}55; }}
.pat {{ display:inline-block; font-size:11px; padding:1px 7px; border-radius:999px; border:1px solid {t['accent']}77; color:{t['text']}; margin:2px 3px 0 0; }}
canvas {{ width:100%; height:140px; display:block; }}
.muted {{ color:{t['muted']}; font-size:12px; }}
</style>

<div class="phone"><div class="screen" id="scr">
  <div class="notch"></div><div class="grain"></div>
  <div class="prog" id="prog"></div>
  <div class="toast" id="toast"></div>
  <div class="cap"><div class="who" id="who"></div><div class="line" id="line">Press ▶ to watch the episode the way a viewer would.</div><div class="sd" id="sd"></div></div>
  <div class="rail"><small>ATTN</small><div class="meter"><b id="meter"></b></div><small id="aval">–</small></div>
  <div class="swipe" id="swipe"><span>⬆︎</span><br>swipe risk</div>
  <div class="eye"><div class="big" id="eye">100%</div><div class="lbl">predicted still watching</div></div>
  <div class="ts" id="ts">0:00</div>
</div></div>

<div class="side">
  <div class="panel">
    <div class="ctrl">
      <button class="btn on" id="play">▶ Play</button>
      <button class="btn" id="restart">↺ Restart</button>
      <button class="btn sp" data-s="1">1×</button><button class="btn sp" data-s="2">2×</button><button class="btn sp" data-s="4">4×</button>
      <span class="muted">Space = play/pause · ←/→ = step</span>
    </div>
    <input type="range" id="scrub" min="0" max="{max(1, len(agg['A']) - 1)}" step="0.1" value="0">
  </div>
  <div class="panel"><h5>Audience leaking, live</h5><canvas id="cv" width="760" height="280"></canvas>
    <div class="muted">Blue line = predicted % still watching. Red ticks = drop-off windows.</div></div>
  <div class="panel"><h5 id="bt">Beat</h5><div id="dims"></div><div id="pats" style="margin-top:6px"></div></div>
  <div class="panel"><h5>Top drop-offs (click to jump)</h5><div id="drops"></div></div>
</div>
</div>
<script>
const D = {data_json};
function esc(x) {{ return String(x).replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c])); }}
const C = D.c;
const n = D.A.length;
function hex(h) {{ h=h.replace('#',''); return [parseInt(h.substr(0,2),16),parseInt(h.substr(2,2),16),parseInt(h.substr(4,2),16)]; }}
function mix(a,b,k) {{ const x=hex(a), y=hex(b); return 'rgb('+x.map((v,i)=>Math.round(v+(y[i]-v)*k)).join(',')+')'; }}
function acol(a) {{ return a<50 ? mix(C.low, C.mid, a/50) : mix(C.mid, C.high, (a-50)/50); }}
function fmt(s) {{ s=Math.max(0,Math.floor(s)); return Math.floor(s/60)+':'+String(s%60).padStart(2,'0'); }}
const prog = document.getElementById('prog');
for (let i=0;i<n;i++) {{ const el=document.createElement('i'); el.style.background=acol(D.A[i]); el.title=fmt(i)+' · A '+Math.round(D.A[i]); el.onclick=()=>seek(i); prog.appendChild(el); }}
const drops = document.getElementById('drops');
D.drops.forEach(d => {{
  const el=document.createElement('div'); el.className='drop'; el.id='drop'+d.rank;
  el.innerHTML='<span><b>⚠ '+d.rank+' · '+esc(d.label)+'</b><br><span class="muted">'+esc(d.weak.join(' · '))+'</span><br>'+d.pats.map(p=>'<span class="pat">'+esc(p)+'</span>').join('')+'</span><span><b>−'+d.lost.toFixed(1)+'</b><br><span class="muted">pts</span></span>';
  el.onclick=()=>{{ seek(d.s); }}; drops.appendChild(el);
}});
if (!D.drops.length) drops.innerHTML='<div class="muted">No window crosses the drop-off threshold. Nice.</div>';
let t=0, playing=false, speed=1, last=null, lastBeat=-1, lastGhost=0;
const cv=document.getElementById('cv'), ctx=cv.getContext('2d');
function draw() {{
  const W=cv.width, H=cv.height, pad=30;
  ctx.clearRect(0,0,W,H);
  ctx.strokeStyle=C.border; ctx.lineWidth=1; ctx.fillStyle=C.muted; ctx.font='20px Inter';
  [0,50,100].forEach(v=>{{ const y=H-pad-(H-2*pad)*v/100; ctx.beginPath(); ctx.moveTo(pad,y); ctx.lineTo(W-6,y); ctx.stroke(); ctx.fillText(v+'%',0,y+6); }});
  D.drops.forEach(d=>{{ const x0=pad+(W-pad-6)*d.s/Math.max(1,n-1), x1=pad+(W-pad-6)*d.e/Math.max(1,n-1); ctx.fillStyle=C.low+'33'; ctx.fillRect(x0,pad,x1-x0,H-2*pad); }});
  ctx.strokeStyle=C.high; ctx.lineWidth=4; ctx.beginPath();
  const upto=Math.min(n-1, Math.floor(t));
  for (let i=0;i<=upto;i++) {{ const x=pad+(W-pad-6)*i/Math.max(1,n-1), y=H-pad-(H-2*pad)*D.R[i]; i?ctx.lineTo(x,y):ctx.moveTo(x,y); }}
  ctx.stroke();
  const xi=pad+(W-pad-6)*upto/Math.max(1,n-1), yi=H-pad-(H-2*pad)*D.R[upto];
  ctx.fillStyle=C.accent; ctx.beginPath(); ctx.arc(xi,yi,8,0,7); ctx.fill();
}}
function render() {{
  const s=Math.min(n-1, Math.floor(t));
  const bi=D.idx[s], b=D.beats[bi], a=D.A[s];
  document.getElementById('ts').textContent=fmt(t)+' / '+fmt(D.dur);
  document.getElementById('eye').textContent=Math.round(100*D.R[s])+'%';
  document.getElementById('aval').textContent=Math.round(a);
  const m=document.getElementById('meter'); m.style.height=a+'%'; m.style.background=acol(a);
  document.getElementById('scr').style.background='linear-gradient(160deg,'+acol(a)+', #0b0b0f 75%)';
  [...prog.children].forEach((el,i)=>el.classList.toggle('past', i<=s));
  document.getElementById('scrub').value=t;
  if (bi!==lastBeat) {{
    lastBeat=bi;
    const isAct = (b.type==='action'||b.type==='pause');
    document.getElementById('who').innerHTML=(isAct?'🎬 scene':esc(b.who)+(b.type==='vo'?' (V.O.)':''))+(b.rw?'<span class="rw">rewritten</span>':'');
    const ln=document.getElementById('line'); ln.textContent=b.text; ln.className='line'+(isAct?' action':'');
    document.getElementById('sd').textContent=b.sd;
    document.getElementById('bt').textContent='Beat #'+b.id+' · '+fmt(b.s)+'–'+fmt(b.e);
    document.getElementById('dims').innerHTML=Object.entries(b.dims).map(([k,v])=>'<div class="dimrow"><span>'+esc(k)+'</span><span class="bar"><b style="width:'+v+'%;background:'+acol(v)+'"></b></span><span>'+v+'</span></div>').join('');
    document.getElementById('pats').innerHTML=b.pats.map(p=>'<span class="pat">'+esc(p)+'</span>').join('');
  }}
  const dz=D.drops.find(d=>s>=d.s && s<d.e);
  const toast=document.getElementById('toast');
  D.drops.forEach(d=>document.getElementById('drop'+d.rank).classList.toggle('active', dz===d));
  if (dz) {{ toast.textContent='⚠ Drop-off '+dz.rank+' · '+dz.weak.join(' · ')+(dz.pats.length?' · '+dz.pats.join(', '):''); toast.classList.add('show'); }}
  else toast.classList.remove('show');
  const risk=Math.min(1, D.h[s]/0.04);
  document.getElementById('swipe').style.opacity = risk>0.45 ? risk : 0;
  if (playing && risk>0.5 && performance.now()-lastGhost > 650/speed) {{
    lastGhost=performance.now(); const g=document.createElement('div'); g.className='ghost'; g.textContent='👆';
    g.style.left=(30+Math.random()*220)+'px'; document.getElementById('scr').appendChild(g); setTimeout(()=>g.remove(),1600);
  }}
  draw();
}}
function loop(ts) {{
  if (!playing) {{ last=null; return; }}
  if (last!==null) t += (ts-last)/1000*speed;
  last=ts;
  if (t>=n-0.01) {{ t=n-0.01; playing=false; setPlay(); render(); return; }}
  render(); requestAnimationFrame(loop);
}}
function setPlay() {{ document.getElementById('play').textContent = playing?'⏸ Pause':'▶ Play'; }}
function seek(s) {{ t=Math.max(0,Math.min(n-0.01,s)); lastBeat=-1; render(); }}
document.getElementById('play').onclick=()=>{{ playing=!playing; if (playing && t>=n-0.02) t=0; setPlay(); requestAnimationFrame(loop); }};
document.getElementById('restart').onclick=()=>{{ seek(0); }};
document.getElementById('scrub').oninput=e=>{{ seek(parseFloat(e.target.value)); }};
document.querySelectorAll('.sp').forEach(b=>{{ b.onclick=()=>{{ speed=parseFloat(b.dataset.s); document.querySelectorAll('.sp').forEach(x=>x.classList.remove('on')); b.classList.add('on'); }}; }});
document.querySelector('.sp[data-s="1"]').classList.add('on');
document.addEventListener('keydown', e=>{{ if (e.code==='Space') {{ e.preventDefault(); document.getElementById('play').click(); }}
  if (e.code==='ArrowRight') seek(Math.floor(t)+1); if (e.code==='ArrowLeft') seek(Math.floor(t)-1); }});
render();
</script>
"""
