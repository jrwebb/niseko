"""Deterministic safety rules that turn bulletin signals into one Action State.

Principles (see the PRD):
1. Worst wins: red, then orange, then blue, then green.
2. Green needs positive evidence that the gates are open. Silence on gates
   carries the previous day's gate status forward.
3. The LLM proposes signals, this code decides. Keyword checks can only make
   the result more cautious, except green, which they must confirm.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

RED = "HIGH_RISK_STAY_OUT"
ORANGE = "WIND_SLAB_ALERT"
BLUE = "GROOMERS_ONLY"
GREEN = "GATES_OPEN"
STATES = [RED, ORANGE, BLUE, GREEN]

OPEN, CLOSED, UNKNOWN = "OPEN", "CLOSED", "NOT_MENTIONED"

WIND_LIMIT_MS = 10.0


@dataclass
class Signals:
    red: list[str] = field(default_factory=list)
    orange: list[str] = field(default_factory=list)
    blue: list[str] = field(default_factory=list)
    gates: str = UNKNOWN


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", text) if s.strip()]


_COASTAL = re.compile(r"coastal|cape|benkei|kamui|sea of japan", re.I)
_WIND_READING = re.compile(r"(?<![a-z])(?:[NSEW]{0,3})(\d+(?:\.\d+)?)\s*m/s", re.I)
_THRESHOLD_WORDS = re.compile(r"(below|under|than|drops? to|less)\s*$", re.I)


def max_mountain_wind(text: str) -> float | None:
    """Largest wind or gust reading at the resort stations, ignoring coastal capes."""
    best = None
    for sentence in _sentences(text):
        if _COASTAL.search(sentence):
            continue
        for m in _WIND_READING.finditer(sentence):
            if _THRESHOLD_WORDS.search(sentence[: m.start()]):
                continue
            value = float(m.group(1))
            best = value if best is None else max(best, value)
    return best


_HIGH_DANGER = re.compile(r"\b(very high|high|extreme)\b", re.I)
_DANGER_NOUN = re.compile(r"\b(risk|danger|hazard)\b", re.I)
_NOT_HIGH = re.compile(r"not (particularly |that |so |very )?high|high[- ]pressure|high elevation", re.I)
_ACCIDENT = re.compile(
    r"(avalanche accident|accident|avalanche|fatality)\s+(has\s+)?(occurred|happened|took place)", re.I
)
_RED_PHRASES = re.compile(r"blizzard|avoid (the )?(gull(y|ies)|steep)|gully bottoms?|stay out", re.I)

_ORANGE_STRONG = re.compile(
    r"considerable (avalanche )?(risk|danger)|easily fractur|poor visibility|visibility (is )?(marginal|poor)|marginal visibility|flat light|low light|whiteout",
    re.I,
)
_ORANGE_WEAK = re.compile(r"wind slab|slab|snow ?drift|drifting|wind deposit|cornice|blowing snow", re.I)

_BLUE = re.compile(
    r"not possible|impossible|(is|are|remain|kept|stays?) closed|cannot be opened|awaiting more snow"
    r"|not suitable|bamboo|bush|taranbo|tarambo|stumps?|hidden rocks|rocks and stones|shallow snow",
    re.I,
)
_GATES_OPEN = re.compile(
    r"\bgates?\b[^.]{0,40}\b(are|is|now|were|have been|has been)\s+(now\s+)?open(ed)?\b"
    r"|\boff[- ]piste (skiing |riding |access )?is (now )?possible",
    re.I,
)
_NEGATION = re.compile(r"\b(not|cannot|can't|no|closed|until)\b", re.I)


def keyword_signals(english_text: str, include_weak: bool = False) -> Signals:
    """Scan the English text. Strong patterns always count; weak ones only when
    there is no LLM extraction to rely on."""
    sig = Signals()
    for sentence in _sentences(english_text):
        low = sentence.lower()
        if _HIGH_DANGER.search(sentence) and _DANGER_NOUN.search(sentence) and not _NOT_HIGH.search(sentence):
            sig.red.append(f"Danger rated high: \"{sentence[:120]}\"")
        if _ACCIDENT.search(sentence) and "last season" not in low:
            sig.red.append(f"Accident reported: \"{sentence[:120]}\"")
        if _RED_PHRASES.search(sentence):
            sig.red.append(f"Strict warning: \"{sentence[:120]}\"")
        if _ORANGE_STRONG.search(sentence):
            sig.orange.append(f"Visibility or fracturing: \"{sentence[:120]}\"")
        if include_weak and _ORANGE_WEAK.search(sentence):
            sig.orange.append(f"Wind slab or cornice: \"{sentence[:120]}\"")
        if _BLUE.search(sentence):
            sig.blue.append(f"Off-piste closed or thin: \"{sentence[:120]}\"")
        if _GATES_OPEN.search(sentence) and not _NEGATION.search(sentence):
            sig.gates = OPEN
    wind = max_mountain_wind(english_text)
    if wind is not None and wind > WIND_LIMIT_MS:
        sig.orange.append(f"Mountain wind {wind:g} m/s (over {WIND_LIMIT_MS:g})")
    if sig.blue:
        sig.gates = CLOSED
    return sig


def merge(keywords: Signals, llm: Signals | None) -> Signals:
    """Combine keyword and LLM signals. Caution from either side counts.
    Open gates need both sides to agree when the LLM ran."""
    if llm is None:
        return keywords
    merged = Signals(
        red=keywords.red + llm.red,
        orange=keywords.orange + llm.orange,
        blue=keywords.blue + llm.blue,
    )
    if CLOSED in (keywords.gates, llm.gates) or merged.blue:
        merged.gates = CLOSED
    elif keywords.gates == OPEN and llm.gates == OPEN:
        merged.gates = OPEN
    else:
        merged.gates = UNKNOWN
    return merged


def decide(signals: Signals, previous_gates: str | None) -> tuple[str, str, list[str]]:
    """Return (action_state, gates_status_used, reasons)."""
    gates = signals.gates
    if gates == UNKNOWN:
        gates = previous_gates if previous_gates in (OPEN, CLOSED) else CLOSED
    if signals.red:
        return RED, gates, signals.red
    if signals.orange:
        return ORANGE, gates, signals.orange
    if gates != OPEN:
        reasons = signals.blue or ["Gates not confirmed open in today's bulletin"]
        return BLUE, gates, reasons
    return GREEN, gates, ["Bulletin says the gates are open and lists no hazards"]


BANNERS = {
    RED: "STAY ON THE GROOMERS",
    ORANGE: "STAY INBOUNDS TODAY",
    BLUE: "GROOMERS ONLY TODAY",
    GREEN: "GREAT DAY INBOUNDS",
}

DEFAULT_WHY_TODAY = {
    RED: "The avalanche bulletin carries a serious warning today. Conditions outside the ropes are dangerous.",
    ORANGE: "Wind is building slabs and fragile cornices on the upper mountain. They can break with little warning.",
    BLUE: "There isn't enough snow off-piste yet. Rocks, stumps and bushes sit just under the surface.",
    GREEN: "Some gates are open, but only for riders with avalanche gear, training and a partner.",
}
