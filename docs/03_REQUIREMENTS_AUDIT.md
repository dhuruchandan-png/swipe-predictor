# Requirements audit (10 Dec 2026)

Checked against the Quest 02 brief (screenshots 05a-05d) and the build contract. "Test" names point at `tests/test_requirements.py` unless noted.

| # | Requirement (brief) | Status | Evidence |
|---|---|---|---|
| 1 | Paste one episode (dialogue + scene directions) | Met | EN, Hindi, Hinglish, Tamil, screenplay layout and bare lines parse (`cases/`, `TestRobustness`) |
| 2 | Beats + timing, ~2.5 words/s, actions and pauses add time | Met, with a documented deviation | Default is 4 syllables/s (fairer for Indic text); the brief's 2.5 words/s is a sidebar toggle (`TestTiming`) |
| 3 | Reference library of 10+ real long-form videos | **Not met with real data** | Code and schema are ready (12 videos, 3 held out), but the loaded library is **synthetic demo data** and every card says so (`TestLibrary`). Team B must log the real sheet |
| 4 | Score every moment 0-100 on six dimensions, using library patterns, explained | Met | `TestScoring`: six dimensions in range, reason on every beat, cited pattern IDs exist, P07 cap enforced in code |
| 5 | Heatmap, drop-offs with timestamp and reason, Retention, Hook (first 3s), Cliffhanger (last 5s), unlock prediction | Met | `TestMaths` recomputes survival, hook, cliffhanger and unlock independently; `TestDropoffs` |
| 6 | Rewrite drop-offs, re-score, before and after | Met | `TestFix`; UI cycle in `tests/test_app_ui.py`. Rewrites are offline templates unless an AI key works |
| R1 | Scores are predictions and the tool says so | Met | Exact sentence on screen, report, beat sheet, CSV and JSON (`TestDisclaimer`) |
| R2 | Every score and drop-off has a reason | Met | Universal invariant on every case |
| R3 | Official APIs only, video-level data, no commenter details | Met | No scraper imports, official endpoints only, author fields never written (`TestCompliance`) |
| R4 | Scripts private, rewrites original | Met | Script text never logged (`test_analytics_events_never_contain_script_text`); rewrites never equal library lines |
| R5 | No harmful stereotypes, explicit content, glorified violence in rewrites | Met, rule-based | Blocklist now covers inflections ("raped"), plus an LLM safety pass when a key works. A word list is not a stereotype detector |
| L1-L3 | Read, Predict, Fix | Met | |
| P1-P3 | Regional languages, A/B openings, batch scan | Met | Hindi, Hinglish, Tamil analyse. Regional claim limited to what was tested |
| D1 | Working demo | Met | https://swipe-predictor-magicroll.streamlit.app/ |
| D2 | 2-minute walkthrough | Script in docs/02 section 10; not recorded |
| D3 | Short note on tools, scoring logic and level | Draft in `docs/04_ONE_PAGE_NOTE.md`; needs the real backtest number |

## Defects found and fixed in this audit
1. Beat-sheet export carried a paraphrased disclaimer, not the brief's sentence.
2. Demo-library evidence read like real data ("dipped in 3 of 9 reference videos"). It now says "(DEMO data, not real videos)".
3. A script with no dialogue (for example only a title) left an empty result that crashed the UI. It now shows a clear message.
4. Very short or very long scripts produced misleading Retention (a one-liner scored 90). A length warning now appears outside 30-150s.
5. Bare lines with no speaker names were timed as stage directions. They are now read as dialogue.
6. P23 (payback) matched "beg" inside "beginning"; the emotion lexicon matched "rage" inside "courage" and "average". Word boundaries added.
7. The offline blocklist missed "raped", "sexual" and similar inflections.
8. `ui/player.py` did not compile on Python 3.11 (backslash in an f-string); the app only ran on newer Pythons.
9. Hindi title lines (`शीर्षक:`) were read as a speaker.
10. Business logic lived in the UI (A/B "why", export builders). Moved into the engine so it is tested.
11. `aggregate.run` repeated the survival loop and rescanned every beat each second. One helper, linear time, identical numbers (verified against golden values).
12. `pytest` was missing from requirements and `.venv` from `.gitignore`.

## Still open (honest list)
- Library and backtest are demo data. Do not quote rho = +0.36 (synthetic).
- The offline rule judge is keyword-based. It scores Hindi and Tamil mainly through structure (timing, questions, length), not meaning. Use an AI judge for real language understanding.
- Gemini judging is wired but not yet confirmed live with the team's key; a Claude key in the deployed secrets is rejected (401).
- Constants (h0, weights, fatigue window) are priors, not fitted. Tune only against the real backtest.
- Retention is not comparable across episodes of very different length.
