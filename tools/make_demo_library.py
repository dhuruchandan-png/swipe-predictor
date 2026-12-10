"""Generates the DEMO reference library so the app runs before Team B finishes logging.

EVERY ROW IS SYNTHETIC and every video_id starts with DEMO-, which makes the app show a
"Demo library — replace before judging" banner. Replace data/library_observations.csv
with your real Google Sheet export (same columns) and the banner disappears.

Run:  python tools/make_demo_library.py
"""
import csv
import json
import random
from pathlib import Path

random.seed(7)
DATA = Path(__file__).resolve().parent.parent / "data"

VIDEOS = [
    # library category: HIDDEN IDENTITY / REVENGE micro-dramas (one trope, several apps and languages)
    ("DEMO-V01", "Demo app full movie: hidden billionaire husband", "app_full_movie", "English", "1:38:10", "N"),
    ("DEMO-V02", "Demo app full movie: the maid is the heiress", "app_full_movie", "English", "1:52:30", "N"),
    ("DEMO-V03", "Demo app full movie: divorced, then revealed as CEO", "app_full_movie", "English", "1:29:45", "N"),
    ("DEMO-V04", "Demo app full movie: the delivery boy owns the hotel", "app_full_movie", "English", "1:41:05", "Y"),
    ("DEMO-V05", "Demo Indian micro-drama compilation: ghar jamai ka sach", "indian_microdrama", "Hindi", "58:40", "N"),
    ("DEMO-V06", "Demo Indian micro-drama compilation: bahu ki asli pehchaan", "indian_microdrama", "Hindi", "1:02:15", "Y"),
    ("DEMO-V07", "Demo Hinglish web-series episode: undercover intern", "web_series", "Hinglish", "28:30", "N"),
    ("DEMO-V08", "Demo Hinglish web-series episode: the driver's revenge", "web_series", "Hinglish", "31:00", "N"),
    ("DEMO-V09", "Demo short film: the stranger at the wedding", "short_film", "English", "14:20", "N"),
    ("DEMO-V10", "Demo short film: the heir in the kitchen", "short_film", "Hindi", "11:50", "N"),
    ("DEMO-V11", "Demo Tamil micro-drama compilation: hidden heir", "regional", "Tamil", "54:10", "Y"),
    ("DEMO-V12", "Demo Telugu micro-drama compilation: revenge bride", "regional", "Telugu", "47:35", "N"),
]

# (peak/dip, dims, one-line paraphrase in our own words)
MOMENTS = {
    "public_humiliation": ("Peak", "Hook↑ Emotion↑", "In-laws mock the son-in-law and throw his gift on the floor at the party"),
    "disguised_status": ("Peak", "Curiosity↑ Emotion↑", "Viewer sees the 'poor' husband quietly take a call from his company board"),
    "status_symbol_reveal": ("Peak", "Curiosity↑ Hook↑", "Hotel staff bow and call the delivery boy 'Sir' in front of the guests"),
    "near_reveal": ("Peak", "Curiosity↑", "Her old friend starts to say who she really is, then the lights go out"),
    "identity_reveal": ("Peak", "Conflict↑ Emotion↑ Curiosity↑", "The maid is introduced on stage as the chairman's missing daughter"),
    "payback": ("Peak", "Emotion↑ Conflict↑", "The cousin who mocked her has to apologise to keep his job"),
    "mid_sentence_cut": ("Peak", "Curiosity↑", "Episode cuts as the lawyer opens the will and reads the first name"),
    "slap_confrontation": ("Peak", "Conflict↑ Emotion↑", "Mother-in-law raises her hand to slap her and the husband catches it"),
    "phone_exposition": ("Dip", "Pace↓ Curiosity↓", "Long phone call recapping why he hid his identity in the first place"),
    "monologue_exposition": ("Dip", "Pace↓ Curiosity↓", "Grandfather explains the family company history at the dinner table"),
    "villain_monologue": ("Dip", "Pace↓ Curiosity↓", "The ex keeps insulting her for a full minute with nothing new happening"),
    "small_talk": ("Dip", "Pace↓ Conflict↓", "Guests chat about the food and the weather before the drama starts"),
    "establishing_shot": ("Dip", "Hook↓ Pace↓", "Slow drone shot of the mansion before anyone appears"),
    "resolved_ending": ("Dip", "Curiosity↓", "Scene ends with the family reconciled and nothing left open"),
}

PLAN = {
    "DEMO-V01": ["public_humiliation", "disguised_status", "identity_reveal", "phone_exposition", "villain_monologue"],
    "DEMO-V02": ["status_symbol_reveal", "near_reveal", "payback", "monologue_exposition", "small_talk"],
    "DEMO-V03": ["public_humiliation", "identity_reveal", "mid_sentence_cut", "villain_monologue", "establishing_shot"],
    "DEMO-V04": ["disguised_status", "status_symbol_reveal", "payback", "phone_exposition", "small_talk"],
    "DEMO-V05": ["public_humiliation", "near_reveal", "identity_reveal", "monologue_exposition", "villain_monologue"],
    "DEMO-V06": ["slap_confrontation", "disguised_status", "payback", "phone_exposition", "resolved_ending"],
    "DEMO-V07": ["disguised_status", "status_symbol_reveal", "mid_sentence_cut", "small_talk", "phone_exposition"],
    "DEMO-V08": ["public_humiliation", "payback", "near_reveal", "villain_monologue", "monologue_exposition"],
    "DEMO-V09": ["near_reveal", "identity_reveal", "mid_sentence_cut", "establishing_shot", "resolved_ending"],
    "DEMO-V10": ["disguised_status", "slap_confrontation", "identity_reveal", "monologue_exposition", "small_talk"],
    "DEMO-V11": ["public_humiliation", "status_symbol_reveal", "identity_reveal", "villain_monologue", "phone_exposition"],
    "DEMO-V12": ["public_humiliation", "payback", "mid_sentence_cut", "phone_exposition", "establishing_shot"],
}


def mmss(total_s):
    if total_s >= 3600:
        return f"{total_s // 3600}:{(total_s % 3600) // 60:02d}:{total_s % 60:02d}"
    return f"{total_s // 60}:{total_s % 60:02d}"


def main():
    rows = []
    for vid, title, vtype, lang, dur, held in VIDEOS:
        parts = [int(x) for x in dur.split(":")]
        total = parts[0] * 3600 + parts[1] * 60 + parts[2] if len(parts) == 3 else parts[0] * 60 + parts[1]
        for k, mt in enumerate(PLAN[vid]):
            pd_, dims, line = MOMENTS[mt]
            t = int(total * (0.08 + 0.18 * k + random.uniform(0, 0.06)))
            inten = round(random.uniform(0.75, 1.0) if pd_ == "Peak" else random.uniform(0.05, 0.3), 2)
            comments = random.randint(3, 14) if pd_ == "Peak" else random.randint(0, 2)
            rows.append([vid, title, vtype, lang, dur, mmss(t), pd_, inten, line, mt, dims, comments, held])
    with open(DATA / "library_observations.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Video ID", "Title", "Type", "Language", "Duration", "Time", "Peak/Dip", "Intensity (0-1)",
                    "What happens (our words)", "Moment type", "Dimensions affected", "Timestamp-comment mentions",
                    "Held out? (Y/N)"])
        w.writerows(rows)
    with open(DATA / "library_template.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Video ID", "Title", "Type", "Language", "Duration", "Time", "Peak/Dip", "Intensity (0-1)",
                    "What happens (our words)", "Moment type", "Dimensions affected", "Timestamp-comment mentions",
                    "Held out? (Y/N)"])
        w.writerow(["V05", "<official upload title>", "app_full_movie", "English", "1:38:10", "14:10", "Dip", "0.15",
                    "He explains on a phone call why he hid his identity", "phone_exposition", "Pace↓ Curiosity↓", "0", "N"])
        w.writerow(["V05", "<official upload title>", "app_full_movie", "English", "1:38:10", "22:05", "Peak", "0.95",
                    "Hotel staff bow and call the 'delivery boy' Sir in front of the in-laws", "status_symbol_reveal", "Curiosity↑ Hook↑", "9", "N"])

    # DEMO backtest: 3 held-out videos x 20 segments (one line per 5% of runtime, our own words)
    bt = {"_note": "SYNTHETIC demo. Replace with your 3 real held-out videos: 20 one-line segment descriptions "
                   "(our own words) + the 20 Most Replayed readings you noted by hand (0-1).", "videos": []}
    segs_template = [
        ("Slow drone shot of the mansion at night", 0.15), ("Relatives chat about the wedding menu", 0.12),
        ("The quiet son-in-law arrives carrying a cheap gift", 0.35),
        ("Mother-in-law throws his gift on the floor in front of guests", 0.85), ("Guests laugh; he stays calm and silent", 0.65),
        ("Father-in-law lectures him about the family business at length", 0.2), ("The cousin keeps insulting him with nothing new", 0.15),
        ("Phone call: he explains to his assistant why he is hiding who he is", 0.15),
        ("Viewer sees his phone light up: 'Board meeting, Chairman'", 0.8), ("Close-up: he declines the call and smiles", 0.7),
        ("His wife asks who keeps calling him", 0.55), ("The family argues in circles about his 'useless' job", 0.3),
        ("Cousin threatens to have him thrown out by morning", 0.6), ("Quiet scene: wife packs his bag in tears", 0.35),
        ("Hotel manager walks in and freezes on seeing him", 0.75),
        ("Staff line up and bow: 'Welcome, Sir'", 0.95), ("Everyone turns to the mother-in-law", 0.7),
        ("Cousin is told he no longer has a job", 0.75), ("His old friend starts to say his real name", 0.8),
        ("Cut to black mid-sentence", 1.0),
    ]
    for vid in ("DEMO-V04", "DEMO-V06", "DEMO-V11"):
        segs = [(d, max(0.0, min(1.0, round(v + random.uniform(-0.18, 0.18), 2)))) for d, v in segs_template]
        bt["videos"].append({"video_id": vid, "segments": [d for d, _ in segs], "observed": [v for _, v in segs]})
    with open(DATA / "backtest_demo.json", "w", encoding="utf-8") as f:
        json.dump(bt, f, indent=1, ensure_ascii=False)
    print(f"wrote {len(rows)} demo observations, template, backtest demo")


if __name__ == "__main__":
    main()
