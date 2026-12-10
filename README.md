# 🎬 Swipe Predictor: for Magicroll AI (Quest 02)

**Find the exact second viewers will swipe away, before the episode is made.**
Paste a 1–2 minute micro-drama script and get a second-by-second attention heatmap, the top drop-offs with reasons backed by
patterns from real drama videos, Retention / Hook / Cliffhanger / Unlock scores, and rewrites that fix the weak moments, re-scored before vs after.

> ⚠️ **Attention scores are AI estimates, not real audience data for this script.**

## Run it (2 minutes)
```bash
pip install -r requirements.txt pytest
pytest -q                 # ~125 offline tests (engine, requirements, script cases, headless UI)
streamlit run app.py
```
Works with **no API key** (offline rule judge). For the AI judges, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and add
`ANTHROPIC_API_KEY` (and optionally `GEMINI_API_KEY`), or paste keys into the sidebar for this session only.

## What's inside
- **Pipeline:** ① parse beats (LLM) → ② timing (4 syllables/s, Indic-aware; or the brief's 2.5 words/s) → ③ pattern library with live "x of N" evidence →
  ④ judges (Claude / Gemini / rule judge; pattern caps enforced in code) → ⑤ attention A(t) → hazard → "% still watching" → ⑥ rewrites + safety pass + re-score.
- **14 tabs, 4 themes (Notis default, Grid, Night, Paper):** Playback & Heatmap (9:16 phone simulator, clickable strip, beat inspector) · Drop-offs · Fix Lab · A/B Openings · Series Scan ·
  What-if Tuner · Beat Editor · Script Doctor chat · Library · Backtest · Credit Saver · Export · Test Lab · How it works.
- **Docs:** `docs/01_Analysis_Nine_Checks_Five_Decisions_Component_Map.md` (why and what) and `docs/02_CLAUDE_CODE_PROMPT.md` (paste into Claude Code).

## Testing
| Layer | Command | What it proves |
|---|---|---|
| Script cases | `python tools/run_cases.py` | 14 scripts (EN, Hindi, Hinglish, Tamil, screenplay, one-liner, empty, overlong...) each with a stated purpose, expected ranges and head-to-head checks |
| Requirements | `pytest tests/test_requirements.py -v` | one test per brief rule and maths formula, recomputed independently; privacy and compliance checks |
| Headless UI | `pytest tests/test_app_ui.py` | the real app: samples, Fix Lab apply/undo, Test Lab |
| Engine | `pytest tests/test_engine.py` | units |

**Add your own case:** drop `my_case.txt` into `cases/`, run `python tools/run_cases.py --scaffold cases/my_case.txt`, then edit the generated
`my_case.json` to what you *expect* (not what the tool happened to output) and say why in `"why"`. It is picked up by the CLI, pytest and the app's
**Test Lab** tab (which also accepts uploads). `--judges auto` re-runs structure checks with the AI judges. Format: see `engine/cases.py`.

## Finding the reference videos (YouTube Data API v3, official, Team B tool)
One-time key: Google Cloud console → create/select a project → **APIs & Services → Library → YouTube Data API v3 → Enable** →
**Credentials → Create credentials → API key** → restrict it to *YouTube Data API v3*. Put it in `.streamlit/secrets.toml` as `YOUTUBE_API_KEY`
(or `export YOUTUBE_API_KEY=...`). **Do not add it to Streamlit Cloud**: the deployed app never calls YouTube.
```bash
python tools/youtube_discover.py --dry-run            # plan only, spends nothing
python tools/youtube_discover.py --max-searches 6     # -> data/youtube_candidates/candidates_<date>.csv
python tools/youtube_comments.py VIDEO_ID --max 500   # -> timestamp mention counts for the library sheet
python tools/youtube_discover.py --purge              # delete stored API data older than 30 days
```
What it does: `search.list` (queries in `data/youtube_queries.json`, ordered by relevance) → `videos.list` (`snippet,contentDetails` only) to keep
real long-form, non-live, de-duplicated videos → a CSV for Team B to **check by hand** (Most Replayed visible? the rights holder's own channel?
set `keep=Y`). It never writes library rows, never reads Most Replayed, never requests views or likes, drops comment author fields, and stamps a
`delete_by` date 30 days out. `search.list` has its own small daily allowance, so searches are capped per run (`--max-searches`). Mocked tests: `tests/test_youtube.py`.

## Before judging
1. Replace `data/library_observations.csv` with the team's hand-logged sheet (columns in `data/library_template.csv`). The DEMO banner disappears.
2. Save the 3 held-out videos as `data/backtest_real.json` (shape of `data/backtest_demo.json`) and run the Backtest tab.
3. Deploy on Streamlit Community Cloud (secrets in app settings) and pre-run the samples to warm the cache.

## Compliance
Most Replayed read by hand (no API exists; no scraping) · library lines are our own paraphrases · YouTube Data API for `videos.list` and
`commentThreads.list` only, keeping text + date and dropping author fields at ingestion · no scores from views or likes · scripts never stored
(in-memory hash cache) · rewrites original, no stereotypes, explicit content or glorified violence, with a second safety check.
