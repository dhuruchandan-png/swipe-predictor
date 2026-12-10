# 🎬 Swipe Predictor: for Magicroll AI (Quest 02)

**Find the exact second viewers will swipe away, before the episode is made.**
Paste a 1–2 minute micro-drama script and get a second-by-second attention heatmap, the top drop-offs with reasons backed by
patterns from real drama videos, Retention / Hook / Cliffhanger / Unlock scores, and rewrites that fix the weak moments, re-scored before vs after.

> ⚠️ **Attention scores are AI estimates, not real audience data for this script.**

## Run it (2 minutes)
```bash
pip install -r requirements.txt
pytest -q                 # 16 offline tests
streamlit run app.py
```
Works with **no API key** (offline rule judge). For the AI judges, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and add
`ANTHROPIC_API_KEY` (and optionally `GEMINI_API_KEY`), or paste keys into the sidebar for this session only.

## What's inside
- **Pipeline:** ① parse beats (LLM) → ② timing (4 syllables/s, Indic-aware; or the brief's 2.5 words/s) → ③ pattern library with live "x of N" evidence →
  ④ judges (Claude / Gemini / rule judge; pattern caps enforced in code) → ⑤ attention A(t) → hazard → "% still watching" → ⑥ rewrites + safety pass + re-score.
- **13 tabs:** Playback & Heatmap (9:16 phone simulator, clickable strip, beat inspector) · Drop-offs · Fix Lab · A/B Openings · Series Scan ·
  What-if Tuner · Beat Editor · Script Doctor chat · Library · Backtest · Credit Saver · Export · How it works.
- **Docs:** `docs/01_Analysis_Nine_Checks_Five_Decisions_Component_Map.md` (why and what) and `docs/02_CLAUDE_CODE_PROMPT.md` (paste into Claude Code).

## Before judging
1. Replace `data/library_observations.csv` with the team's hand-logged sheet (columns in `data/library_template.csv`). The DEMO banner disappears.
2. Save the 3 held-out videos as `data/backtest_real.json` (shape of `data/backtest_demo.json`) and run the Backtest tab.
3. Deploy on Streamlit Community Cloud (secrets in app settings) and pre-run the samples to warm the cache.

## Compliance
Most Replayed read by hand (no API exists; no scraping) · library lines are our own paraphrases · YouTube Data API for `videos.list` and
`commentThreads.list` only, keeping text + date and dropping author fields at ingestion · no scores from views or likes · scripts never stored
(in-memory hash cache) · rewrites original, no stereotypes, explicit content or glorified violence, with a second safety check.
