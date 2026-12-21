"""Claude extraction of bulletin signals into a strict schema.

The model only extracts facts. It never picks the Action State: rules.py does.
"""
from __future__ import annotations

import os
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from .rules import CLOSED, OPEN, UNKNOWN, Signals

MODEL = os.environ.get("SAFEGLANCE_MODEL", "claude-opus-5-5")


class Hazard(BaseModel):
    icon: Literal["cornice", "slab", "wind", "visibility", "rocks", "trees", "gully", "cold", "storm"]
    label: str = Field(description="3 to 6 plain-English words, e.g. 'Fragile cornices above 800m'.")


class Extraction(BaseModel):
    gates_status: Literal["OPEN", "CLOSED", "NOT_MENTIONED"] = Field(
        description=(
            "OPEN only if the bulletin explicitly says backcountry gates are open or off-piste is possible today. "
            "CLOSED if it says gates are closed, off-piste is not possible, or there is not enough snow. "
            "NOT_MENTIONED otherwise. A single named gate being closed for the season does not count as CLOSED."
        )
    )
    danger_high: bool = Field(
        description=(
            "True if today's avalanche risk is rated high, very high or extreme, riders are told to avoid steep slopes "
            "or gullies, or a severe storm or blizzard is happening now. A forecast that risk will rise later, with "
            "risk low today, is not enough: use wind_or_slab_caution for that."
        )
    )
    accident_reported: bool = Field(description="True if an avalanche accident in the last few days is reported.")
    wind_or_slab_caution: bool = Field(
        description="True if mountain wind is over 10 m/s, wind slabs or drifts are developing, cornices are fragile, risk is considerable or moderate and rising, or visibility is poor or flat light."
    )
    thin_cover: bool = Field(description="True if off-piste has rocks, stumps, bamboo, bushes or too little snow.")
    summary: str = Field(description="One plain-English sentence under 20 words for a resort skier.")
    why_today: str = Field(
        description=(
            "One or two plain factual sentences, under 30 words, stating the main reason from today's bulletin "
            "to stay inside the ropes. Third person, calm tone, no slang, no instructions, no 'I' or 'we'. "
            "Example: 'An avalanche caught a skier at Mikaeri yesterday. Gate 10 stays closed this season.'"
        )
    )
    hazards: List[Hazard] = Field(description="Up to 3 most important hazards today.")
    base_temp_c: Optional[float] = Field(None, description="Resort base temperature in C, if given.")
    new_snow_cm: Optional[float] = Field(None, description="New snow in cm since the previous report, if given.")
    visibility: Literal["GOOD", "MARGINAL", "POOR", "UNKNOWN"]


SYSTEM_INSTRUCTION = """You extract facts from the daily Niseko Avalanche Information bulletin
(written in Japanese and English) for a phone app used by a young resort skier with no
avalanche training or equipment.

Rules:
- Only report what today's bulletin says. Never guess or soften warnings.
- Ignore coastal cape wind readings and air pressure; use resort station readings (Moiwa, Mikaeri, Hirafu, Annupuri).
- Background or history (past seasons, why a rule exists) is not today's condition.
- When unsure whether something is safe, choose the more cautious value.
- Plain English, no jargon. Never say a slope or day is "safe".
- The bulletin comes from the Niseko Avalanche Institute, not ski patrol. Attribute it correctly.
"""


def available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


class ExtractionFailed(RuntimeError):
    pass


def extract(full_text: str) -> Extraction:
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_INSTRUCTION,
        output_config={"effort": "medium"},
        messages=[{"role": "user", "content": f"Today's bulletin:\n\n{full_text}"}],
        output_format=Extraction,
    )
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        # Refusal or truncation: run.py falls back to the keyword rules.
        raise ExtractionFailed(f"stop_reason={response.stop_reason}")
    return response.parsed_output


def to_signals(ex: Extraction) -> Signals:
    sig = Signals(gates={"OPEN": OPEN, "CLOSED": CLOSED}.get(ex.gates_status, UNKNOWN))
    if ex.danger_high:
        sig.red.append("LLM: danger high, storm or strict warning")
    if ex.accident_reported:
        sig.red.append("LLM: recent avalanche accident")
    if ex.wind_or_slab_caution:
        sig.orange.append("LLM: wind, slabs, cornices or poor visibility")
    if ex.thin_cover:
        sig.blue.append("LLM: thin cover off-piste")
    return sig
