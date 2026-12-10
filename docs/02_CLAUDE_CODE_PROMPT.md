# Claude Code Prompt — Swipe Predictor for Magicroll AI (Quest 02)

> **How to use:** unzip `swipe-predictor.zip`, open the folder in Claude Code, and paste everything below as your first message.
> The app is **already built and tested** (16 offline tests pass; every tab runs). Your job is to get it running, plug in the team's
> real data and keys, deploy it, and harden it for a live demo. If the zip is missing, §12 has everything needed to rebuild it from scratch.

---

## 0. Your role

You are the technical lead for a team of 2–3 MBA students (not advanced coders) in a **4-hour hackathon**. Build partner rules:

- **Don't redesign.** The architecture, formulas and rules below are decided. Change something only if it's broken, and tell us what you changed and why.
- **A demo that works live beats extra features.** "It Works Live" is worth 30/100. Never leave the app broken: run `pytest -q` and the smoke test (§9) after every change.
- Explain in simple words, give exact commands, and commit after each working step.
- Read `docs/01_Analysis_Nine_Checks_Five_Decisions_Component_Map.md` first. It holds the Nine Checks, the Cut, the Five Decisions and the Component Map this build follows.

**Likely judging:** It Works Live 30 · Fit With The Problem 25 · GTM Thinking 20 · Real Proof 15 · Clear Demo 10.

---

## 1. The problem (from the brief)

**"Find the exact moment viewers will swipe away, before the episode is made."** Micro-dramas are 1–2 minute vertical episodes with a hook in the first 3 seconds and a cliffhanger at the end. Creators learn where viewers dropped only after shooting and publishing. Build a tool that reads an episode script and produces a **second-by-second attention heatmap**, shows **where** viewers will swipe and **why**, and **rewrites** the weak moments.

Steps: paste the script → beats + timing (brief: ~2.5 words/s; actions and pauses add time) → ground in a reference library of **10+ real long-form drama videos** (Most Replayed peaks, timestamped comments, our own notes) → score every moment 0–100 on **Hook, Conflict, Curiosity, Emotion, Pace, Clarity**, using and explaining library patterns → heatmap + drop-offs with timestamp and reason + **Retention Score, Hook Score (first 3s), Cliffhanger Score (last 5s), unlock prediction** → rewrite each drop-off and re-score, before vs after.

**Levels:** Lv1 Read (library + heatmap) · Lv2 Predict (drop-offs with real examples + scores) · Lv3 Fix (rewrites + re-score + before/after). **Power-ups:** Indian regional languages · A/B two openings · batch scan to name the weakest episode. **We target Lv3 + A/B + batch scan + Hindi/Hinglish.**

**Rules (non-negotiable):**
1. Scores are predictions, not facts, and the tool says so. Exact disclaimer: **"Attention scores are AI estimates, not real audience data for this script."**
2. Every score and drop-off has a reason a writer can understand.
3. Public data and official APIs only. Video-level data; never store commenters' names or personal details.
4. Keep scripts private. Rewrites are original: no copied dialogue or scenes.
5. No harmful stereotypes, explicit content or glorified violence in rewrites.

**Company fit (Magicroll AI, magicroll.ai):** its Magic Agent goes describe → *get a script* → *approve the voiceover before rendering* → build scenes → export. Pricing is **24 credits = 1 finished minute** (Spark $23/month for 200 credits; Flow $39 for 350). Its clipper already gives a 1–100 "Virality Score" and "Multi-Hook Retention Testing" *generates* hooks, but nothing tells a writer **which second** of a script will lose viewers. We position the tool as a **pre-render QA gate between "get a script" and "approve the voiceover"**. That is a concept pitch, not a live integration; never claim one.

---

## 1b. Reference library category (decided): HIDDEN IDENTITY / REVENGE micro-dramas

The 12-video library uses **one plot type across several apps and languages**: a mistreated "nobody" (son-in-law, maid, delivery boy, intern, bride) is secretly the heir / CEO / owner, is humiliated, nearly exposed, then revealed, and the bullies pay. Why this category:
- **Exact format match.** Micro-drama apps (ReelShort, DramaBox and others) and Indian apps (Kuku TV, Story TV) put long "full movie" compilations of these series on YouTube, and long uploads are where Most Replayed appears.
- **Sharper patterns.** With the same plot type everywhere, a pattern like "status-symbol reveal peaked in x of N videos" compares like with like.
- **A unique angle.** We can show how the *same* reveal lands in English, Hindi/Hinglish and Tamil/Telugu, which also supports the regional-language power-up.

**The 12 videos (same split as our plan)**

| Slot | What to find | Count | Held out |
|---|---|---|---|
| Format match | Official app channel "full movie" uploads, English (hidden billionaire / heiress / CEO revenge) | 4 | 1 |
| Indian micro-drama | Official Kuku TV / Story TV-style long compilations, Hindi | 2 | 1 |
| Hinglish | Hinglish web-series episodes with an undercover / hidden-identity arc | 2 | 0 |
| Twist structure | Short films (8–20 min) built around an identity reveal | 2 | 0 |
| Regional | Tamil and Telugu (or Kannada) versions of the same plot type | 2 | 1 |

**Selection checks (Team B):** the Most Replayed graph is visible (needs high views; open the video and check); the upload is on the rights holder's own channel (skip re-upload or compilation channels that don't own the show); a mix of strong and flat curves. Use `videos.list` to confirm duration and channel before logging.

**Moment-type vocabulary for the sheet** (use these exact snake_case values so `patterns.json` counts them):
`public_humiliation · disguised_status · status_symbol_reveal · near_reveal · identity_reveal · payback · mid_sentence_cut · slap_confrontation · phone_exposition · monologue_exposition · villain_monologue · small_talk · establishing_shot · resolved_ending · repeated_argument · secret_object_reveal · silent_entry_reaction · threat_ultimatum`

**Trope patterns added to `data/patterns.json`** (on top of the general P01–P20; evidence is still computed from the sheet):
- **P21** dramatic irony: the viewer knows the hidden identity, the bully doesn't (peak, Curiosity ≥ 70)
- **P22** near-reveal interrupted (peak, Curiosity ≥ 75)
- **P23** payback: the humiliator is forced to regret it (peak, Emotion and Conflict ≥ 70; rewrites keep it non-violent)
- **P24** status-symbol reveal: black card, convoy, staff bowing, "Sir" (peak, Curiosity ≥ 70)
- **P25** villain gloating > 8s with no new threat (dip, Pace ≤ 40, Curiosity ≤ 45)

Team B: rename, merge or delete patterns to match what you actually observe. Keep IDs stable and never type counts.

**Rewrites stay on-trope but original:** no copied lines or scenes from any existing app series; humiliation can't lean on caste, religion, region, class or body stereotypes; payback beats are non-violent (firing, exposure, apology, losing a deal), never glorified harm.

---

## 2. Design principle

**AI does the reading; code does the maths.** The LLM parses beats and gives rubric scores with reasons and pattern IDs. Timing, pattern caps/floors, the ensemble, the attention curve, hazard, survival and every headline number are deterministic Python, so results are reproducible and explainable. A **rule judge** runs offline, so the app works with **no API key at all**.

---

## 3. What's in the repo

```
app.py                     Streamlit UI (13 tabs, Night/Paper themes, sidebar keys/judges/timing)
engine/llm.py              Claude (structured outputs → forced tool → JSON text fallback), Gemini; session-only keys
engine/parse.py            ① PARSE: LLM beats JSON + offline line parser (EN / Hindi / Hinglish, V.O., (beat), [3s] tags)
engine/timing.py           ② TIME: 4 syllables/s (Indic aksharas) or brief 2.5 words/s; +1.0 action, +0.5 pause, +1.5 reaction, ×0.85 shout
engine/library.py          ③ RETRIEVE: loads library CSV + patterns.json; computes "x of N" evidence LIVE; pattern condition matcher
engine/score.py            ④ SCORE: LLM judges + rule judge; pattern caps/floors enforced in code; median + min–max band
engine/aggregate.py        ⑤ AGGREGATE: A(t), open-question ledger, fatigue, hazard, survival, headline scores, drop-offs
engine/rewrite.py          ⑥ FIX: target picker, LLM rewrite, offline templates, safety pass, apply, beats→script
engine/pipeline.py         orchestrator, SHA-256 cache key, A/B, series scan, overrides, what-if re-aggregate
engine/extras.py           backtest (Spearman + permutation p), Script Doctor chat (+offline), credit calc, exports
engine/lexicon.py          EN/Hinglish/Hindi keyword lists (offline parser + rule judge only)
ui/theme.py, charts.py, player.py   CSS themes, Plotly figures, 9:16 phone playback component (pure JS)
data/patterns.json         25 seed pattern RULES (P01–P20 general + P21–P25 hidden identity / revenge). Evidence counts are never typed here
data/library_observations.csv  DEMO library (synthetic hidden-identity/revenge rows, IDs start "DEMO-") → replace with the real sheet
data/library_template.csv  the sheet's exact columns + one example row
data/backtest_demo.json    DEMO backtest (synthetic) → replace with 3 real held-out videos
samples/                   5 original test scripts: hidden identity & revenge (trope match), strong, weak (slow exposition), Hinglish, 3-episode series
tools/youtube_comments.py  official YouTube Data API comment pull (text + date only; author fields dropped)
tools/make_demo_library.py regenerates the demo data
tests/test_engine.py       16 offline tests
.streamlit/config.toml, secrets.toml.example, requirements.txt
```

---

## 4. Your tasks, in order (commit after each)

### Task 1: Run it locally (≈ 5 min)
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q                                              # expect: 16 passed
streamlit run app.py
```
Click **🕶️ Hidden identity & revenge**, **💪 Strong draft**, then **🐢 Weak draft**. Expect the weak draft to score far lower, with drop-offs citing P07/P09/P13/P25 (exposition, small talk, villain gloating), and the trope sample to fire P22/P23/P24. Open every tab once. If anything errors, fix it before moving on.

### Task 2: Add keys and verify the AI path (≈ 10 min)
- `cp .streamlit/secrets.toml.example .streamlit/secrets.toml`, then fill in `ANTHROPIC_API_KEY` (and `GEMINI_API_KEY` if we have one). **Never commit secrets.toml.**
- **Check the current model IDs** in each provider's docs and set `CLAUDE_MODEL`, `CLAUDE_FAST_MODEL` and `GEMINI_MODEL` (defaults: `claude-sonnet-5-5`, `claude-haiku-5-5`, `gemini-2.5-flash`).
- Re-run both samples. Confirm: the sidebar shows Claude ● on, the result chip lists the judges (e.g. `claude, gemini, rules`), no "judge failed" warning, parser = claude, reasons read like a script editor, and the Fix Lab produces written rewrites (source = claude, not offline).
- If the structured-output call errors on our SDK version, `engine/llm.py` already falls back to forced tool use, then JSON-in-text. Only touch it if all three fail; print the error first.

### Task 3: Plug in Team B's real reference library (as soon as they have rows)
- Export the Google Sheet as CSV with the columns in `data/library_template.csv`:
  `Video ID · Title · Type · Language · Duration · Time · Peak/Dip · Intensity (0-1) · What happens (our words) · Moment type · Dimensions affected · Timestamp-comment mentions · Held out? (Y/N)`
- Save it as `data/library_observations.csv` (video IDs must NOT start with "DEMO", so the demo banner disappears). Mark 3 videos `Held out = Y`.
- **Moment type** values must match the `moment_types` in `data/patterns.json`. Use the vocabulary in §1b (`disguised_status`, `status_symbol_reveal`, `near_reveal`, `identity_reveal`, `payback`, `villain_monologue`, …). Add new types to the right patterns, or add new patterns (keep IDs stable). Evidence ("dipped in x of N reference videos") is computed from the CSV automatically. **Never hard-code a count anywhere.**
- Edit pattern names and rules to match what the team actually saw. A pattern with 0 matches shows "not yet seen in the library: treat as a hypothesis", which is honest. Keep it or delete it.
- The Library tab can also take the CSV by upload (session only) for a quick check.

### Task 4: Real backtest (Real Proof = 15 pts)
- Held-out set = 1 English app full movie + 1 Hindi compilation + 1 Tamil/Telugu video (see §1b).
- For each of the 3 held-out videos, write **20 one-line segment descriptions in our own words** (one per 5% of runtime) and the **20 Most Replayed readings** noted by hand (0–1).
- Put them in `data/backtest_real.json` in the same shape as `data/backtest_demo.json`:
  `{"videos":[{"video_id":"V10","segments":[20 strings],"observed":[20 floats]}, …]}`
- The Backtest tab already loads `backtest_real.json` automatically when it exists (demo is only the fallback) and hides the "synthetic" banner. Verify that.
- Run it with the AI judges. Report **ρ, n, permutation p, per-video ρ** and the caveats (small n, eyeballed readings, replays ≠ swipes). If ρ ≤ 0, tell us. Don't tune the constants to force it; that's the kill criterion.
- Optional: use the What-if Tuner to see whether h₀/weights change ρ, and if you adopt new priors, say "tuned on held-out" in the note.

### Task 5: Deploy (≈ 10 min, do it early and redeploy at the end)
- Push to a **public GitHub repo** (no secrets; `.gitignore` already excludes `secrets.toml`).
- Streamlit Community Cloud → New app → repo, branch `main`, file `app.py` → Advanced → **Secrets**: paste the contents of `secrets.toml`.
- Open the live URL in an incognito window; run the smoke test (§9) on it.

### Task 6: Hardening for the live demo (≈ 15 min)
- **Pre-warm the cache:** after deploy, run the three samples once so the demo hits the in-memory cache (same script + settings → instant, identical numbers).
- If an LLM call takes more than ~40s for a 90s script, lower `max_tokens` or switch the fast judge off in the sidebar. The rule judge always stays as the safety net.
- Check that the disclaimer shows on screen and inside the exported report.
- Test a fresh script the team hasn't used, plus one Hindi (Devanagari) script.

### Task 7 (only if time): stretch
- **TTS timing** for the demo script: measure the real audio length per line (Sarvam Bulbul for Hindi/Hinglish; any TTS for English) and store it as `duration_override` per beat. Claim it only if done.
- **Embedding retrieval** of the 3 nearest library moments per beat (brute-force cosine in numpy; < 300 rows), shown on the beat inspector.
- **Surprise metric:** ask the LLM to predict the next beat, then score how surprising the real one is; show it as an extra column.

---

## 5. Data contracts (do not change field names)

**Beat (parse output, after `normalise_beats`)**
```json
{"id":1,"type":"dialogue|action|pause|vo","speaker":"MEERA","text":"…","scene_direction":"(shouting)",
 "new_info":true,"question_opened":[{"id":"Q1","q":"Why is her name on the will?"}],"question_closed":["Q1"],
 "stakes_change":-2..2,"emotion_label":"shame","shouting":false,"reaction_shot":false,"cut_mid_reveal":false,
 "duration_override":null}
```
Timing adds `start, end, duration, timing{…breakdown}`.

**Judge output per beat:** `{"beat_id", "reason" (written first), "patterns":["P07"], "hook","conflict","curiosity","emotion","pace","clarity"}` (integers 0–100).

**Pattern (`data/patterns.json`)**: `id, name, direction (peak|dip), dimensions, moment_types[], rule (text), condition{…}, caps{dim:max} | floors{dim:min}`. Condition keys: `position (first3|last5|after3), type_in, keywords (lexicon names), regex, new_info, stakes_min/max, prev_stakes_min, opens_question, closes_question, min_run (seconds of one speaker's continuous run), min_duration, max_duration, open_loops_max, shouting, reaction_shot, cut_mid_reveal, speaker_missing`.

---

## 6. Scoring maths (implemented in `engine/aggregate.py`; keep it identical)

- Rubric anchors at 20 / 50 / 80+ (Hook: greeting → mild trouble → humiliation/threat in the first second; Conflict: none → verbal → direct confrontation with visible stakes; Curiosity: all answered → one mild question → a new specific question; Emotion: flat → recognisable → peak feeling with a reaction shot; Pace: > 10s nothing new → new info every 5–8s → a turn every ≤ 3s; Clarity: can't tell who/what/why → mostly clear → instantly clear half-watching, audio only).
- `A(t) = 0.25·Cur + 0.20·Conf + 0.20·Emo + 0.15·Pace + 0.10·Clar + 0.10·Hook`; for t < 3s: `0.6·Hook + 0.4·A`. (Weights are re-normalised if the tuner changes them.)
- Open-question ledger: Curiosity += min(15, 5 × open questions); −5 when a beat closes a question and opens none. **Judges score Curiosity for the beat itself**, so it isn't counted twice.
- Fatigue `F(t) = min(1, since_new/12)`.
- Hazard `h(t) = h0·exp(−(A−50)/25)·(1+F)`, h0 = 0.012/s, ×3 for t < 3s, capped at 0.6. Survival `R(t) = Π(1−h)`.
- Retention = 100 × mean R; Completion = R(end); Hook = mean A over 0–3s; Cliffhanger (last 5s) = 0.4·Cur + 0.3·(min(open,3)/3 × 100) + 0.2·Emo + 0.1·(cut-mid-reveal × 100); Unlock = logistic(−4 + 0.05·Cliff + 0.03·Ret), bands Low < 0.4 ≤ Medium < 0.7 ≤ High, labelled a heuristic.
- **Drop-offs:** seconds ≥ 3 where h > 1.5 × median(h over seconds ≥ 3) **or** A < 40; contiguous seconds (gap ≤ 2) form a window; ranked by audience lost (R before − R after); top 3; each has weak dimensions, the worst beat, its reason, dip patterns with evidence and example library lines.
- Confidence band = min–max of A(t) across judges; headline Retention band across judges.
- Determinism: temperature 0; cache key = SHA-256(script + parser + judges + timing mode + version); run ID shown.
- **These constants are priors, not facts.** Tune only against the backtest, and say so.

**Why these differ from the first plan:** drop-offs skip 0–3s (the ×3 opening would always flag it) and add the A < 40 floor (a uniformly slow script otherwise flags nothing); open-question credit is code-only; pattern caps/floors are applied in code after every judge. Keep these.

---

## 7. Compliance checklist (verify before submitting)

- [ ] No scrapers, no watch-page HTML, no Apify "Most Replayed" actors. Most Replayed was read **by hand**, and the note says so.
- [ ] No third-party transcripts; every library line is our own paraphrase.
- [ ] `tools/youtube_comments.py` keeps only `textOriginal` + `publishedAt`; author name, channel ID and profile URL are never stored; excerpts deleted within 30 days.
- [ ] No scores from API views or likes (YouTube derived-metrics policy); `videos.list` is used only to check that a video is long-form and official.
- [ ] No copied dialogue in the library, samples or rewrites; rewrite prompt bans + blocked words + LLM safety pass.
- [ ] Scripts are not stored server-side (in-memory hash cache); the sidebar says so; keys typed in the sidebar stay in session memory only.
- [ ] Disclaimer banner on screen + in exports; confidence band; honest backtest ρ with n.
- [ ] The demo library banner is gone (real sheet loaded) **or** we say clearly that the library is a demo.
- [ ] Regional-language claim limited to what we tested (Hindi/Hinglish).

---

## 8. Things you must not do

- Don't invent evidence counts, library rows or backtest numbers. If the team hasn't logged it, the UI must say "demo" or "hypothesis".
- Don't let the LLM produce headline numbers, and don't remove the rule-judge fallback.
- Don't add login, a database or n8n/Make. Don't store scripts.
- Don't claim a live Magicroll integration; the beat-sheet export is a concept.
- Don't change the disclaimer text.

---

## 9. Smoke test (run after every change and on the live URL)

1. Home loads with no error; the disclaimer is visible; the sidebar shows judge status.
2. Hidden identity & revenge sample → 5 KPI cards, phone plays, the heat strip is clickable and the inspector shows P22/P23/P24 with evidence.
3. Weak draft → ≥ 1 drop-off citing an exposition/small-talk/gloating pattern; Retention clearly lower than the strong samples.
4. Fix Lab → Generate → Apply → before/after deltas show Retention up; Undo works.
5. A/B → Opening B (the strong cold open) wins. Series → Episode 2 named weakest, with the paywall flag at "after 2".
6. Script Doctor answers "What happens at 0:20?" with beat, score and patterns.
7. Backtest runs; the Export downloads open.
8. Paste a fresh Hindi (Devanagari) script → it parses, times and scores.
9. `pytest -q` → all green.

---

## 10. Our 2-minute walkthrough (the UI is built for this)

1. **0:00–0:15.** "Creators only learn where viewers swipe after they've paid to render. We predict it from the script." Click **Weak draft**.
2. **0:15–0:45.** Press ▶ on the phone: the attention meter drains and swipe ghosts rise during the phone call. Click the red window: "Pace 13, Curiosity 25. P07 exposition monologue: dipped in *x of N* of our hidden-identity reference videos," then open *Real examples*. (Optional 5s cut: load the 🕶️ sample and show the staff-bowing beat firing P24.)
3. **0:45–1:10.** Survival curve and scores: "With nothing new for 12 seconds viewers leak; open questions hold them." Hook, Cliffhanger, Retention, Unlock, plus the band from three judges.
4. **1:10–1:35.** **Fix Lab** → Generate → accept → Apply: the phone call becomes one line plus an object reveal; curves overlay; Retention goes up (balloons).
5. **1:35–1:55.** **Backtest**: "On 3 held-out videos, predicted attention ranks moments with ρ = [real number], n = 60. Small sample, so it's directional."
6. **1:55–2:00.** **Credit Saver**: "Every score is an AI estimate, not audience data. Built to sit in Magicroll's script step, before render credits are spent."

**Q&A ready:** *Why only hidden-identity / revenge videos?* It's the format's dominant plot type, the apps publish long full-movie cuts of it (so Most Replayed exists), and keeping one plot type makes the pattern counts comparable across English, Hindi and Tamil/Telugu. *Most Replayed automatically?* Not legally: no API, and scraping breaks the rules, so we read it by hand as the brief allows. *Do replays show swipes?* No. Peaks mean interest and dips mean relatively low interest; we say so on screen. *Why trust the numbers?* Every score cites a counted pattern, code enforces the rules, three judges give a band, and we report a backtest ρ.

---

## 11. The 1-page note (draft it from the app)

Tools (Claude Code, Streamlit, Plotly, Claude/Gemini APIs, YouTube Data API, Google Sheets) · scoring logic (§6 in 6 lines) · library method (12 hidden-identity / revenge videos across 3 apps/channels and 4 languages, hand-noted Most Replayed, timestamp comments as corroboration, x of N) · backtest result with n and caveats · level reached (Lv3 + A/B + batch + Hindi/Hinglish) · compliance (§7) · GTM: buyers = AI micro-drama studios, Indian micro-drama apps, Magicroll media-house customers; wedge = free check on the first 3 episodes (the ad episodes), paid season scans; distribution = embedded in Magicroll's script step.

---

## 12. Rebuild from scratch (only if the zip is lost)

Stack: Python 3.11+, Streamlit ≥ 1.50, Plotly, pandas, anthropic, google-genai. Build in this order, testing each step with the four sample scripts:
1. `timing.py` (syllables incl. Devanagari aksharas; allowances; per-second grid) → 2. `parse.py` (schema in §5; offline parser handling `NAME: line`, `NAME (V.O.):`, `[action]`, `(beat)`, `[3s]`, `INT./EXT.`, CAPS-name screenplay format; long lines split into ≤ 2-sentence beats) → 3. `library.py` + `patterns.json` (25 rules: P01–P20 general + P21–P25 from §1b; evidence from the CSV) → 4. `score.py` (LLM judge prompt with rubric, pattern block, few-shot, previous 3 beats + ledger; rule judge; caps/floors; ensemble) → 5. `aggregate.py` (§6 exactly) → 6. `rewrite.py` (targets = top drop-offs + Hook < 60 opening + Cliffhanger < 60 ending; techniques: sharper line / faster reveal / new hook / sharper cliffhanger; safety) → 7. `pipeline.py` + `extras.py` → 8. `app.py` with the 13 tabs: Playback & Heatmap (phone component + clickable strip + inspector + 6-dim grid + survival + attention band), Drop-offs, Fix Lab, A/B, Series, What-if Tuner, Beat Editor, Script Doctor, Library, Backtest, Credit Saver, Export, How it works. Diverging colour for attention: red (low) → grey (50) → blue (high), never red–green.
