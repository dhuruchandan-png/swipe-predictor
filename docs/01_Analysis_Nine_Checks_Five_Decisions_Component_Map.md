# Swipe Predictor for Magicroll AI: Build Analysis

Quest 02 · AI for Entertainment & Storytelling · Mesa School of Business, 10 Dec 2026
Sources: the Quest 02 brief (screenshots 05a–05d, which win any conflict), the team's handoff/master prompt (01), Magicroll company research (02), build research (03), conversation notes (04), and magicroll.ai (read 10 Dec 2026).

---

## 0. The case in one page

| | |
| --- | --- |
| **Problem** | Micro-dramas are 1–2 minute vertical episodes: a hook in the first 3 seconds, a cliffhanger at the end. Creators only learn where viewers dropped **after** the episode is shot, edited and published, when the money is already spent. |
| **Who uses it** | The writer / showrunner of a micro-drama episode (pastes the script, accepts or rejects rewrites, overrides scores). |
| **Who it's for (GTM)** | AI micro-drama studios, Indian micro-drama apps, and Magicroll's own creators and media-house customers. |
| **Where it sits in Magicroll** | Magicroll's Magic Agent flow is: describe → *get a script sized to your target length* → *preview and approve the voiceover before rendering* → build scenes → export. Its agent already "plans scenes and writes a script with hooks, beats, and shot notes". The Swipe Predictor is a **QA gate between "get a script" and "approve the voiceover"**, before any render credits are spent. |
| **Render economics (public)** | 24 credits = 1 finished minute. Spark $23/month for 200 credits (≈ $0.115/credit, ≈ $2.76 per finished minute); Flow $39/month for 350 credits. A 90-second episode ≈ 36 credits ≈ $4.14; an 80-episode season ≈ 2,880 credits ≈ $331 on Spark rates, before any re-renders. |
| **Gap Magicroll already has** | Its clipper scores clips 1–100 for "virality" *before* publishing, and "Multi-Hook Retention Testing" *generates* hook variants, but nothing tells a writer **which second of a script** will lose viewers or **why**. Post-publish "Unified Tracking" is marked "Coming soon". |
| **Input** | One episode script (dialogue + scene directions), English / Hindi / Hinglish. Optional: a batch of episodes; two alternative openings. |
| **Output** | Second-by-second attention heatmap, "% still watching" curve, top-3 drop-offs (timestamp + reason + pattern evidence + real library examples), Retention / Hook (0–3s) / Cliffhanger (last 5s) / Unlock scores, rewrites of weak moments with before/after re-scoring. |
| **Mandatory disclaimer** | "Attention scores are AI estimates, not real audience data for this script." |
| **Likely rubric** | It Works Live 30 · Fit With The Problem 25 · GTM Thinking 20 · Real Proof 15 · Clear Demo 10 (Mesa GTM Buildathon announcement; not 100% confirmed for this quest). |

**Rules the brief fixes (these become code and UI, not AI choices)**

1. Scores are predictions, not facts, and the tool says so (banner on every screen + in every export).
2. Every score and drop-off has a reason a writer can understand (reason written before the number; pattern IDs + "x of N" evidence).
3. Public data and official APIs only. Video-level data; never store commenters' names or personal details.
4. Scripts stay private. Rewrites are original: no copied dialogue or scenes.
5. No harmful stereotypes, explicit content or glorified violence in rewrites.
6. Scores must use patterns from our own reference library of 10+ real long-form drama videos.

---

## 1. The Nine Checks

| # | Check | Answer | Evidence |
| --- | --- | --- | --- |
| **Kill switches** | | | |
| 01 | Problem real? | **YES** | Brief: creators learn drop-off points only after shooting, editing and publishing, "by then the money and time are spent". Magicroll charges per rendered minute (24 credits/min), so a weak beat found after render costs a re-render. Format pressure is extreme: a hook in 3 seconds and a cliffhanger every 1–2 minutes, and discovery is feed-led (Meta × Ormax: 89% of Indian viewers discover micro-dramas through social feeds), so a slow second is a swipe. |
| 02 | Workflow repeated? | **YES** | A season runs to dozens of episodes, each with the same hook → escalation → cliffhanger grid, written and rendered one by one. In Magicroll every video passes through the same "get a script" step. Same friction every episode: no signal before render. |
| 03 | Input available? | **SPLIT** | **YES:** the script (the user pastes it); the rubric (we write it); hand-noted Most Replayed peaks and dips from 12 public long-form videos (the brief explicitly allows noting them by hand); timestamped comments via the official YouTube Data API (`commentThreads.list`). **NO:** real *swipe* data for vertical feeds (no public source); Most Replayed via any API (there is no endpoint; scrapers break the brief and YouTube's terms); other people's transcripts (`captions.download` needs owner access); scores derived from views or likes (YouTube's derived-metrics restriction). → **The Cut** below. |
| **Sizing** | | | |
| 04 | Output valuable? | **YES** | The writer gets a timestamp, the dimension that failed, a plain-English reason, a cited pattern with real examples, and a ready rewrite. It's actionable at the line level, which matches Magicroll's "adjust line by line" editing model. |
| 05 | Impact measurable? | **YES, with caveats** | Inside the build: Spearman ρ between predicted attention and hand-noted Most Replayed intensity on 3 held-out videos (≈ 60 segments); before/after deltas on Retention, Hook and Cliffhanger; determinism (same script hash → same numbers). In the world: predicted drop-off windows vs real retention curves for episodes shipped through the tool (owner analytics). Caveat: Most Replayed measures rewatching on long-form video, not swiping, so it's a proxy for interest. |
| 08 | ROI worth it? | **YES** | Cost per analysis is a handful of LLM calls on a 1–2 minute script; the maths runs locally. Against it: a re-render of a 90-second episode is ≈ 36 credits (≈ $4 at Spark rates) plus team time, multiplied across a season. Avoiding even one re-render per few episodes pays for the check. The tool also works with **zero** API spend (offline rule judge), so the demo can't fail on cost or quota. The brief gives no rupee figures, so ROI is argued on credits and time. |
| **Boundary** | | | |
| 06 | Failure risk OK? | **YES, with guards** | A wrong score costs a writer a few minutes; no money moves and nothing ships automatically. The real risk is false confidence, so: disclaimer banner, judge confidence band, reasons on every score, pattern evidence counts that read "hypothesis" when the library hasn't seen a pattern, an honest backtest ρ with n, and code-enforced pattern caps so one judge can't hallucinate a 95. Rewrite risk (copied or unsafe lines): explicit bans in the prompt + a blocked-word list + a second LLM safety pass. |
| 07 | Judgment protected? | **SPLIT** | **YES** for predictions: the tool advises and decides nothing. **NO** for applying rewrites or changing scores, which are the writer's creative call. → **Human placed exactly there:** every rewrite has an Accept toggle (nothing changes without a click), the Beat Editor lets the writer override any score (marked as an override in exports), and the patched script stays editable. The tool never greenlights or rejects an episode. |
| 09 | Owner clear? | **YES** | The writer/showrunner owns the script and every final call (accept, override, ship). The team owns the reference library and the pattern rules (Team B). Magicroll would own the render step downstream. The tool owns nothing final. |

### The Cut

- **Check 03 fails for "real swipe data" and "automatic Most Replayed / transcripts".** Cut: no claim of measuring true retention; no scraping; no transcript download. Kept: hand-noted Most Replayed (allowed by the brief), our own one-line paraphrases, and official-API comments used only as qualitative corroboration ("a peak that also gets timestamp comments is more believable"). Every score is labelled a prediction.
- **Check 03 fails for view/like-based metrics.** Cut: no engagement score built from API statistics. `videos.list` is used only to confirm a video is long-form and official.
- **Check 07 fails for auto-applying rewrites or locking scores.** The writer accepts each rewrite and can override any score.
- **What survives:** parsing, timing, pattern-grounded scoring, the hazard/survival model, drop-offs with evidence, rewrites with re-scoring, A/B openings, the series scan, the backtest and every add-on below.

---

## 2. The Five Pre-Build Decisions

| # | Decision | Answer |
| --- | --- | --- |
| 1 | **Outcome definition** | For any pasted episode, a writer gets within ~60 seconds a per-second heatmap, the top-3 drop-off windows (timestamp + failing dimensions + reason + pattern evidence with real examples) and the four headline scores, and after accepting fixes sees predicted Retention go up. On 3 held-out reference videos, predicted attention ranks moments in the same order as hand-noted Most Replayed intensity (ρ > 0; target ≥ 0.3, reported with n). |
| 2 | **Baseline** | Today: **zero** pre-render signal; drop-off is known only after publish. A naive "ask an LLM for scores" build gives unexplained numbers that vary run to run. The brief's flat 2.5 words/sec timing drifts for Hindi and Tamil. Render cost: 24 credits per finished minute (≈ $2.76/min on Spark), multiplied across 60–100-episode seasons. |
| 3 | **Workflow change** | Insert a "swipe check" between *get a script* and *approve the voiceover*. The writer's new loop: paste → read the red windows and their reasons → accept/reject rewrites → (optionally) override scores → re-score → render. Team B's job is new too: logging Most Replayed curves by hand and turning them into numbered, counted patterns that the scorer must cite. The LLM only reads and judges; timing, the curve and every headline number are code. |
| 4 | **Measurement plan** | **In the build:** backtest ρ + permutation p-value + per-video ρ; before/after deltas per fix; judge spread (band width); determinism check (same hash → identical headline). **In the world (pilot):** for episodes shipped through the tool, compare real retention at flagged vs unflagged seconds (owner analytics), unlock rate of high- vs low-Cliffhanger episodes, and re-renders per episode before vs after adoption. |
| 5 | **Kill criterion** | **Hackathon:** if Lv3 isn't working at 3:15, freeze Lv2 and demo one re-score. **Model:** pooled backtest ρ ≤ 0 → stop polishing the UI and fix the rubric/patterns; judges disagree by > 30 points on more than 30% of beats → the rubric is unclear, so rewrite anchors; the same script hash gives headline numbers that differ by > 2 points → determinism is broken, so fix it before demoing. **Safety:** any rewrite that copies known dialogue or breaks the content rules gets through the checks → disable auto-rewrite and show suggestions only. **Pilot:** after ~20 shipped episodes, if flagged windows don't show lower real retention than unflagged ones, redesign the scoring. |

---

## 3. Component Map: cell content (text version)

One row per actor; numbers trace the path. The flow ends with the writer, because the system informs and the person decides.

| Actor (role) | Trigger | Input | Context | Processing | Output |
| --- | --- | --- | --- | --- | --- |
| **Writer / showrunner** (owns the script and every final call) | **[1]** Pastes an episode (or a batch, or two openings) and clicks *Predict swipes* | | | | **[14] HUMAN DECISION GATE**: reads drop-offs and reasons; accepts or rejects each rewrite; overrides scores; edits the patched script; decides what goes to render |
| **Library curator (Team B)** (owns evidence) | **[0]** Before the demo: watches 12 long-form videos | Hand-noted Most Replayed readings, peaks and dips; one-line paraphrases | Brief's rules: by hand, own words, no names | Tags moment types, counts "x of N", writes 15–25 patterns, holds out 3 videos | Library CSV + `patterns.json` → **[4]**; held-out set → **[13]** |
| **Streamlit app** (orchestrator + UI, session memory only) | | **[2]** Script text, settings (judges, timing mode, theme), optional keys | SHA-256 cache of this session's runs | Routes steps 3–12; caches by hash; renders tabs | **[12]** Heatmap, phone playback, survival curve, drop-off cards, scores, Fix Lab, A/B, series, tuner, editor, doctor, exports, with the disclaimer on every screen |
| **Claude / Gemini (LLM)** (reads and judges; never computes a headline number) | | **[3]** Parse call: script → beats JSON · **[6]** Score call: beats + context + pattern block + few-shot · **[10]** Rewrite call: flagged beats only · **[11]** Safety call · Script Doctor chat | Rubric anchors 20/50/80, pattern library with evidence counts, the open-question ledger, safety rules | Structured JSON output at temperature 0; reason written before the number; cites pattern IDs | Beats; per-beat scores + reasons + pattern IDs; rewrites; safety verdicts; chat answers |
| **Rule judge** (offline, deterministic) | Always runs, or alone when no key | Beats + features | Keyword lexicons (EN/Hinglish/Hindi), durations | Scores 6 dimensions from features | Third judge for the ensemble; full fallback so the demo never dies |
| **Python engine** (code does the maths) | | | | **[5]** Timing: 4 syllables/s (Indic aksharas) + action/pause/reaction/shout allowances → per-second grid · **[7]** Pattern caps/floors enforced on every judge; ensemble median + min–max band · **[8]** A(t) → open-question bonus → fatigue F(t) → hazard h(t) → survival R(t) → Retention, Completion, Hook, Cliffhanger, Unlock · **[9]** Drop-off windows (after 0:03; h > 1.5× median or A < 40) ranked by audience lost; rewrite targets picked | Numbers + drop-offs → **[12]**; flagged beats → **[10]** |
| **Reference library** (Google Sheet → CSV + JSON) | | | **[4]** Observations + pattern rules; evidence counts computed live | | Evidence ("dipped in x of N", example timestamps, comment medians) → **[6] [9] [12]** |
| **YouTube Data API v3** (official; used offline by Team B) | Team B runs `tools/youtube_comments.py` | `videos.list` (is it long-form and official?), `commentThreads.list` | Policy: no names, no derived metrics, delete excerpts within 30 days | Keeps text + date, regex timestamps, counts mentions | Timestamp-mention counts → library column → **[4]** |
| **Backtest** (proof) | **[13]** Team clicks *Run backtest* | 3 held-out videos × 20 segment lines + 20 observed readings | Same judges and formula, scored blind | Spearman ρ, permutation p, per-video ρ | ρ with n and caveats → **[12]** → pitch |
| **Magicroll Magic Agent** (downstream; **concept, not integrated**) | After **[14]** | Approved script / beat sheet export | | | Voiceover approval and render: credits spent only on a checked script |

**Flow:** 0 → 4 · 1 → 2 → 3 (fail → offline parser) → 5 → 6 + rule judge → 7 → 8 → 9 → 12 → 14. Fix loop: 9 → 10 → 11 → 14 (accept) → 5 → 6 → 7 → 8 → 12 (before/after). Proof: 13 → 12.
**Human gate:** nothing in the script changes and nothing is "approved" by the system. The writer decides at **[14]**.
**Processing separate from AI:** the LLM produces beats, labels, reasons and candidate lines. Timing, caps/floors, the ensemble, every curve and every headline number are deterministic Python.

---

## 4. What we build on top of the friend's plan (and why)

The plan is kept as written (same pipeline, same formulas). Four corrections, each stated in the app's "How it works" tab:

1. **Drop-offs exclude 0:00–0:03.** The ×3 opening hazard is structural, so a pure "> 1.5× median" rule would flag the first seconds of every episode. The opening is judged by the Hook Score instead.
2. **Drop-offs also catch absolute attention < 40.** With a purely relative threshold, a uniformly slow script flags *nothing*, because its median hazard is already high. The weak test script proved this.
3. **No double-counting of open questions.** Judges score Curiosity for what *this* beat adds; code adds +5 per open question (cap +15) and −5 for resolution sag.
4. **Pattern rules are enforced in code, not just requested in the prompt.** Every machine-checkable rule (e.g. P07: dialogue-only run > 10s, stakes ≤ 0, no question opened → Pace ≤ 35, Curiosity ≤ 40) is applied after every judge and logged ("P07: pace 62→35"), so evidence binds the score.

Also: the brief's 2.5 words/sec stays available as a "Brief" timing toggle next to the syllable method, so judges can compare them.

### Add-on features (the "overkill" layer), mapped to the rubric

| Feature | What the user does | Rubric line it serves |
| --- | --- | --- |
| **Phone playback simulator** | Presses ▶ and watches the script play as captions inside a 9:16 phone while attention, "% still watching" and swipe-risk ghosts animate; drop-off toasts pop at the bad seconds | Clear Demo, Fit |
| **Click-to-inspect heat strip + 6-dimension grid** | Clicks any second: radar of the 6 scores with the judge band, reason, patterns with evidence, timing breakdown, ledger, every judge's reason | Fit, Real Proof |
| **Drop-off cards with real examples** | Sees "P07 · dipped in x of N reference videos" plus the library lines and timestamps behind it | Fit (Lv2 "real examples") |
| **Moment table in the brief's exact format** | Time · moment · score · verdict · why | Fit |
| **Fix Lab with accept toggles** | Generates rewrites (sharper line / faster reveal / new hook / sharper cliffhanger), sees before/after side by side with a safety badge, accepts some, re-scores; overlaid curves and deltas; balloons when retention rises; undo | Lv3, Clear Demo |
| **A/B openings** | Pastes two openings; gets a winner with the reason | Power-up, GTM (vs Magicroll's hook generator) |
| **Series scan + paywall flag** | Pastes a mini-series, sets the paywall episode; gets the weakest episode named and flagged if it sits before the paywall | Power-up, GTM |
| **What-if tuner** | Drags weights, h₀, fatigue window, opening multiplier; curve updates instantly with no AI call | Real Proof (shows that code does the maths) |
| **Beat editor** | Overrides scores (instant) or edits lines and re-scores | Check 07 (judgment protected) |
| **Script Doctor chat** | Asks "what happens at 0:24?" or "make the hook stronger" in English, Hindi or Hinglish; answers cite beats and patterns | AI interactivity, Clear Demo |
| **Library explorer** | Pattern cards with evidence bars, moment-type chart, CSV upload to swap in the real sheet | Lv1, Real Proof |
| **Backtest panel** | Runs a blind backtest; ρ, n, permutation p, per-video shape plots, CSV for Sheets | Real Proof (15 pts) |
| **Credit Saver** | Calculates credits and dollars per episode and season at Magicroll's public prices, and the re-renders avoided | GTM Thinking |
| **Exports** | Writer's report (.md), per-second CSV, beats + scores JSON, concept beat sheet for a video agent | GTM, Clear Demo |
| **Night / Paper themes** | Night matches magicroll.ai's near-black site; Paper matches the brief's cream cards | Clear Demo |
| **Offline mode + session-only keys** | Works with no key (rule judge); judges can paste a key in the sidebar during the demo | It Works Live (30 pts) |

---

## 4b. Reference library category: hidden identity / revenge

Decided 10 Dec, 15:29: the 12-video library uses **one plot type across apps and languages**. A mistreated "nobody" is secretly the heir / CEO / owner, is humiliated, nearly exposed, revealed, and the bullies pay.

| Slot | Videos | Held out |
| --- | --- | --- |
| Official app "full movie" uploads, English | 4 | 1 |
| Indian micro-drama compilations (Kuku TV / Story TV style), Hindi | 2 | 1 |
| Hinglish web-series episodes with an undercover arc | 2 | 0 |
| Short films built around an identity reveal | 2 | 0 |
| Tamil and Telugu (or Kannada) versions of the same plot type | 2 | 1 |

**Why:** it's the exact format being scored; the apps publish long full-movie cuts (so Most Replayed exists); one plot type makes "x of N" counts comparable; and comparing the same reveal across English, Hindi and Tamil/Telugu is an angle no other team will have.
**Effect on the checks:** Check 03 gets stronger (lots of long official uploads with Most Replayed). Check 06 gets a trope-specific guard: humiliation can't lean on caste, religion, region or poverty stereotypes, and payback rewrites stay non-violent.
**Trope patterns added:** P21 dramatic irony (viewer knows, bully doesn't) · P22 near-reveal interrupted · P23 payback · P24 status-symbol reveal · P25 villain gloating with no new threat (dip).

---

## 5. Sources

- Quest 02 brief: screenshots 05a–05d (source of truth)
- magicroll.ai homepage: Magic Agent workflow, credits (24 credits = 1 minute), Spark/Flow pricing, "Cinematic Multi-Character Dialogue" template
- Magicroll company dossier (pack file 02): Virality Score, Multi-Hook Retention Testing, "Unified Tracking: Coming soon", ICP (media houses, Indian languages)
- Meta × Ormax, *Micro Dramas: The India Story* (2026): 89% feed discovery; Hindi and English, then Tamil, Telugu and Kannada as leading languages
- YouTube API Services Developer Policies and Derived Metrics policy
- Build research (pack file 03): Mr. HiSum (NeurIPS 2023) on Most Replayed as ground truth; Wilmot & Keller on suspense; Sarvam Bulbul for Indic TTS
