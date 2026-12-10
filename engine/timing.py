"""Step 2 — TIME. Deterministic timing: beats -> start/end seconds -> per-second grid.

Default mode ("syllable"): ~4 syllables/second of conversational speech, because
word length differs a lot across Indian languages (a flat words/sec rate drifts).
"brief" mode reproduces the brief's 2.5 words/second so judges can compare.

Allowances (from the plan):
  +1.0s per action line · +0.5s per explicit pause · +1.5s per reaction shot
  x0.85 for shouting / argument beats (faster delivery)
"""
from __future__ import annotations

import math
import re
import unicodedata

SYLLABLES_PER_SEC = 4.0
WORDS_PER_SEC = 2.5
ACTION_SEC = 1.0
PAUSE_SEC = 0.5
REACTION_SEC = 1.5
SHOUT_FACTOR = 0.85
MIN_DIALOGUE_SEC = 0.8
MAX_ACTION_SEC = 6.0

_INDIC_RANGES = [
    (0x0900, 0x097F),  # Devanagari (Hindi, Marathi)
    (0x0980, 0x09FF),  # Bengali
    (0x0A00, 0x0A7F),  # Gurmukhi
    (0x0A80, 0x0AFF),  # Gujarati
    (0x0B00, 0x0B7F),  # Odia
    (0x0B80, 0x0BFF),  # Tamil
    (0x0C00, 0x0C7F),  # Telugu
    (0x0C80, 0x0CFF),  # Kannada
    (0x0D00, 0x0D7F),  # Malayalam
]


def _is_indic(ch: str) -> bool:
    o = ord(ch)
    return any(a <= o <= b for a, b in _INDIC_RANGES)


def _indic_syllables(word: str) -> int:
    """Count aksharas: consonants and independent vowels, minus consonants killed by a virama."""
    count = 0
    chars = list(word)
    for i, ch in enumerate(chars):
        if not _is_indic(ch):
            continue
        name = unicodedata.name(ch, "")
        if " LETTER " in name and "SIGN" not in name:
            nxt = chars[i + 1] if i + 1 < len(chars) else ""
            if nxt and "VIRAMA" in unicodedata.name(nxt, ""):
                continue  # half consonant, part of a cluster
            count += 1
    return max(count, 1)


_VOWEL_GROUPS = re.compile(r"[aeiouy]+", re.I)


def _latin_syllables(word: str) -> int:
    """Vowel-group heuristic. Works for English and romanised Hinglish ("kyun", "bhai", "dhokha")."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    groups = _VOWEL_GROUPS.findall(w)
    n = len(groups)
    if w.endswith("e") and not w.endswith(("le", "ee", "ye")) and n > 1:
        n -= 1  # silent e (English)
    return max(n, 1)


def count_syllables(text: str) -> int:
    total = 0
    for word in re.findall(r"\S+", text or ""):
        if any(_is_indic(c) for c in word):
            total += _indic_syllables(word)
        elif re.search(r"\d", word):
            total += max(1, len(re.sub(r"\D", "", word)))  # read digits out
        else:
            total += _latin_syllables(word)
    return total


def count_words(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def _sentences(text: str) -> int:
    parts = [p for p in re.split(r"[.!?।]+", text or "") if p.strip()]
    return max(1, len(parts))


def beat_duration(beat: dict, mode: str = "syllable") -> tuple[float, dict]:
    """Return (seconds, breakdown) for one beat. Breakdown is shown in the beat inspector."""
    if beat.get("duration_override"):
        d = float(beat["duration_override"])
        return d, {"override": d, "rule": "explicit timing in script"}

    btype = beat.get("type", "dialogue")
    text = beat.get("text", "") or ""
    bd: dict = {}
    if btype in ("dialogue", "vo"):
        if mode == "brief":
            words = count_words(text)
            speech = words / WORDS_PER_SEC
            bd["words"] = words
            bd["rate"] = f"{WORDS_PER_SEC} words/s (brief)"
        else:
            syl = count_syllables(text)
            speech = syl / SYLLABLES_PER_SEC
            bd["syllables"] = syl
            bd["rate"] = f"{SYLLABLES_PER_SEC} syllables/s"
        speech = max(speech, MIN_DIALOGUE_SEC)
        if beat.get("shouting"):
            speech *= SHOUT_FACTOR
            bd["shouting"] = f"x{SHOUT_FACTOR}"
        bd["speech_s"] = round(speech, 2)
        d = speech
        # a parenthetical scene direction attached to dialogue ("(slams the table)") adds an action
        if (beat.get("scene_direction") or "").strip():
            d += ACTION_SEC
            bd["attached_action_s"] = ACTION_SEC
    elif btype == "pause":
        d = PAUSE_SEC
        bd["pause_s"] = PAUSE_SEC
    else:  # action
        n = _sentences(text)
        d = min(MAX_ACTION_SEC, ACTION_SEC * n)
        bd["action_lines"] = n
        bd["action_s"] = d
    if beat.get("reaction_shot"):
        d += REACTION_SEC
        bd["reaction_s"] = REACTION_SEC
    return round(d, 2), bd


def build_timeline(beats: list[dict], mode: str = "syllable") -> list[dict]:
    """Adds start, end, duration, timing breakdown to each beat (returns new list)."""
    t = 0.0
    out = []
    for b in beats:
        d, bd = beat_duration(b, mode)
        nb = dict(b)
        nb["start"] = round(t, 2)
        nb["duration"] = d
        nb["end"] = round(t + d, 2)
        nb["timing"] = bd
        out.append(nb)
        t += d
    return out


def per_second_index(beats: list[dict]) -> list[int]:
    """For each whole second s, the index of the beat covering s+0.5."""
    if not beats:
        return []
    total = beats[-1]["end"]
    n = max(1, math.ceil(total))
    idx = []
    j = 0
    for s in range(n):
        mid = s + 0.5
        while j < len(beats) - 1 and beats[j]["end"] <= mid:
            j += 1
        idx.append(j)
    return idx


def fmt_ts(sec: float) -> str:
    sec = max(0, int(round(sec)))
    return f"{sec // 60}:{sec % 60:02d}"
