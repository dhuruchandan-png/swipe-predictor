# Swipe Predictor for Magicroll AI: one-page note (draft)

**What it is.** A pre-render QA gate between "get a script" and "approve the voiceover" in Magicroll's Magic Agent flow. Paste one micro-drama episode; get a second-by-second attention heatmap, the top three drop-offs with timestamp, reason and library evidence, Retention / Hook (0-3s) / Cliffhanger (last 5s) scores, an unlock prediction, and rewrites of the weak moments re-scored before and after. This is a concept for Magicroll's flow, not a live integration.

**Tools.** Claude Code (build), Streamlit and Plotly (app), Claude and Gemini APIs (read, score, rewrite), a deterministic rule judge (offline fallback), YouTube Data API v3 (`videos.list`, `commentThreads.list`, text and date only), Google Sheets (reference library), Neon Postgres (anonymous signals only).

**Scoring logic.** AI reads; code computes. (1) Parse into beats. (2) Time each beat: 4 syllables/s (Indic aksharas) plus action, pause and reaction allowances; the brief's 2.5 words/s is a toggle. (3) Score six dimensions 0-100 per beat, each with a written reason and cited library patterns; pattern caps and floors are enforced in code. (4) Attention A(t) is a weighted mix of the six scores. (5) A hazard model turns attention and "time since something new happened" into a per-second chance of leaving; survival gives "% still watching". (6) Drop-offs are windows where hazard is 1.5x the median or attention falls below 40, ranked by audience lost. Constants are priors, tuned only against the backtest.

**Library method.** 12 hidden-identity / revenge videos across apps and languages. Most Replayed peaks and dips read by hand (no API exists; no scraping), timestamp comments as corroboration, patterns written as numbered rules with "x of N" counts computed from the sheet. Three videos held out. *Status: demo data loaded until the real sheet is logged.*

**Accuracy.** Blind backtest on 3 held-out videos, Spearman rho against hand-noted Most Replayed intensity, reported with n and caveats (replays are not swipes). **rho = [pending real data], n = [pending].**

**Level reached.** Lv3 (Fix) plus A/B openings, batch scan with paywall flag, and Hindi / Hinglish / Tamil scripts.

**Compliance.** Scores labelled as AI estimates everywhere (screen and every export). Official APIs only; commenter names never stored; no scores from views or likes. Scripts and rewrite text never stored; only anonymous signals are logged. Rewrites are original and pass a blocklist and a second safety check.

**Go-to-market.** Buyers: AI micro-drama studios, Indian micro-drama apps, Magicroll's media-house customers. Wedge: a free check on the first three (ad) episodes, then paid season scans. Distribution: embedded in Magicroll's script step, so render credits (24 per finished minute) are spent only on a checked script.
