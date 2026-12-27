"""Deterministic structured fact extractor for speech, typed, and document text.

All extracted facts are strictly status='proposed'. This module never confirms
facts, never calls an LLM, and never decides a regulatory pathway.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.models import FactOrigin, FactStatus


@dataclass(frozen=True)
class CandidateFact:
    key: str
    value: Any
    origin: FactOrigin
    status: FactStatus
    evidence: str
    confidence: str  # "high" | "medium" | "low"
    ambiguity_note: str | None = None
    document_id: str | None = None
    document_name: str | None = None


def _snippet(text: str, start: int, end: int, pad: int = 30) -> str:
    lo = max(0, start - pad)
    hi = min(len(text), end + pad)
    return " ".join(text[lo:hi].split())


def extract_candidate_facts(
    text: str,
    origin: FactOrigin = FactOrigin.TYPED,
    document_id: str | None = None,
    document_name: str | None = None,
) -> list[CandidateFact]:
    """Extract supported NiyamSetu business facts as proposed candidates."""
    cleaned = text.strip()
    if not cleaned:
        return []

    lowered = cleaned.lower().replace(",", "")
    candidates: list[CandidateFact] = []

    def add(
        key: str,
        value: Any,
        start: int,
        end: int,
        confidence: str = "medium",
        ambiguity_note: str | None = None,
    ) -> None:
        candidates.append(
            CandidateFact(
                key=key,
                value=value,
                origin=origin,
                status=FactStatus.PROPOSED,
                evidence=_snippet(cleaned, start, end),
                confidence=confidence,
                ambiguity_note=ambiguity_note,
                document_id=document_id,
                document_name=document_name,
            )
        )

    # 1. Turnover: detect ambiguous ranges first (do NOT guess a midpoint).
    range_match = re.search(
        r"(?:between\s+)?(\d+(?:\.\d+)?)\s*(?:to|-|and)\s*(\d+(?:\.\d+)?)\s*(crore|crores|cr|करोड़|lakh|lakhs|lac|lacs|लाख)\b",
        lowered,
    )
    if range_match:
        add(
            key="annual_turnover_inr",
            value=None,
            start=range_match.start(),
            end=range_match.end(),
            confidence="low",
            ambiguity_note="Ranged turnover detected; please enter and confirm one exact annual turnover in INR.",
        )
    else:
        cr_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:crore|crores|cr|करोड़)\b", lowered)
        lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|lacs|लाख)\b", lowered)
        if cr_match:
            add(
                key="annual_turnover_inr",
                value=float(cr_match.group(1)) * 10_000_000,
                start=cr_match.start(),
                end=cr_match.end(),
                confidence="high",
            )
        elif lakh_match:
            add(
                key="annual_turnover_inr",
                value=float(lakh_match.group(1)) * 100_000,
                start=lakh_match.start(),
                end=lakh_match.end(),
                confidence="high",
            )

    # 2. General daily capacity (MT/day or kg/day converted to MT/day).
    mt_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:mt|metric\s*ton(?:ne)?s?)\s*(?:/|per\s*)day\b", lowered)
    kg_match = re.search(r"(\d+(?:\.\d+)?)\s*kg\s*(?:/|per\s*)day\b", lowered)
    meat_context = any(kw in lowered for kw in ("meat", "slaughter"))
    if mt_match:
        add(
            key="daily_capacity_mt",
            value=float(mt_match.group(1)),
            start=mt_match.start(),
            end=mt_match.end(),
            confidence="high",
        )
    elif kg_match and not meat_context:
        add(
            key="daily_capacity_mt",
            value=round(float(kg_match.group(1)) / 1000.0, 6),
            start=kg_match.start(),
            end=kg_match.end(),
            confidence="medium",
        )

    # 3. Dairy capacities.
    milk_lpd = re.search(r"(\d+(?:\.\d+)?)\s*(?:litres|liters|litre|liter|ltrs?|l)\s*(?:/|per\s*)day\b", lowered)
    if milk_lpd and any(kw in lowered for kw in ("milk", "dairy", "दूध")):
        add(
            key="daily_milk_litres",
            value=float(milk_lpd.group(1)),
            start=milk_lpd.start(),
            end=milk_lpd.end(),
            confidence="high",
        )
    milk_solids = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:mt|metric\s*ton(?:ne)?s?)\s*(?:of\s+)?milk\s*solids\s*(?:/|per\s*)(?:annum|year|yr)\b",
        lowered,
    )
    if milk_solids:
        add(
            key="annual_milk_solids_mt",
            value=float(milk_solids.group(1)),
            start=milk_solids.start(),
            end=milk_solids.end(),
            confidence="high",
        )

    # 4. Meat capacities.
    if meat_context and kg_match:
        add(
            key="daily_meat_kg",
            value=float(kg_match.group(1)),
            start=kg_match.start(),
            end=kg_match.end(),
            confidence="high",
        )
    meat_mt_yr = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:mt|metric\s*ton(?:ne)?s?)\s*(?:of\s+)?meat\s*(?:/|per\s*)(?:annum|year|yr)\b",
        lowered,
    )
    if meat_mt_yr:
        add(
            key="annual_meat_mt",
            value=float(meat_mt_yr.group(1)),
            start=meat_mt_yr.start(),
            end=meat_mt_yr.end(),
            confidence="high",
        )

    # 5. Business activity classification (proposed only).
    activity_patterns: list[tuple[str, tuple[str, ...]]] = [
        ("dairy", ("dairy", "milk", "दूध", "डेयरी")),
        ("meat_processing", ("meat", "slaughter", "मांस")),
        ("grain_cereal_pulse_milling", ("flour mill", "grain mill", "pulse mill", "dal mill", "cereal mill")),
        ("street_vendor", ("street vendor", "chaat cart", "hawker", "food truck")),
        ("edible_oil", ("edible oil", "cooking oil", "vegetable oil")),
        ("novel_or_nutraceutical", ("nutraceutical", "novel food", "proprietary food")),
        ("non_food", ("cosmetic soap", "non-food", "detergent")),
        ("general_manufacturing", ("manufactur", "snack", "spice", "pickle", "bakery", "cookie", "jam", "juice", "namkeen", "papad")),
    ]
    for activity_code, keywords in activity_patterns:
        hit = next((kw for kw in keywords if kw in lowered), None)
        if hit:
            idx = lowered.find(hit)
            add(
                key="business_activity",
                value=activity_code,
                start=idx,
                end=idx + len(hit),
                confidence="medium",
            )
            break

    # 6. Special boolean override hints (proposed only).
    if "100% eou" in lowered or "export oriented unit" in lowered or "export-oriented unit" in lowered:
        idx = max(lowered.find("eou"), lowered.find("export"))
        add("is_100_percent_eou", True, max(0, idx), max(0, idx) + 12, confidence="medium")
    if "import" in lowered and any(w in lowered for w in ("ingredient", "additive", "commercial")):
        idx = lowered.find("import")
        add("imports_commercial_ingredients", True, idx, idx + 12, confidence="medium")
    if "multi-state" in lowered or "multiple states" in lowered or "two or more states" in lowered:
        idx = max(lowered.find("multi-state"), lowered.find("multiple states"), lowered.find("two or more"))
        add("multi_state_operation", True, max(0, idx), max(0, idx) + 15, confidence="medium")
    if any(kw in lowered for kw in ("e-commerce", "ecommerce", "online marketplace")):
        idx = max(lowered.find("e-commerce"), lowered.find("ecommerce"), lowered.find("online marketplace"))
        add("sells_via_ecommerce", True, max(0, idx), max(0, idx) + 12, confidence="medium")

    return candidates
