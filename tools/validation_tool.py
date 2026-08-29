"""
tools/validation_tool.py
Validation Tool — validates and normalises LLM JSON output before scoring.

Responsibilities:
  1. Parse raw LLM text to JSON (handles markdown fences).
  2. Validate against the expected schema using Pydantic.
  3. Fill in missing criteria with a default score of 0 and log a warning.
  4. Clip scores that are outside [0, max_score] and log a warning.
  5. Return a validated CriterionResult list and a list of human-readable warnings.
"""
from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


# ── Pydantic models ───────────────────────────────────────────────────────────

class CriterionResult(BaseModel):
    criterion_id:  int
    score:         float
    max_score:     int   = Field(default=10)
    justification: str   = Field(default="")
    evidence:      str   = Field(default="")

    @field_validator("score", mode="before")
    @classmethod
    def coerce_score(cls, v: Any) -> float:
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0


class LLMEvaluation(BaseModel):
    supplier_name:   str
    criteria:        list[CriterionResult]
    risks:           list[str]            = Field(default_factory=list)
    overall_summary: str                  = Field(default="")

    @model_validator(mode="before")
    @classmethod
    def ensure_lists(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if not isinstance(data.get("risks"), list):
                data["risks"] = []
            if not isinstance(data.get("criteria"), list):
                data["criteria"] = []
        return data


# ── Public API ────────────────────────────────────────────────────────────────

class ValidationResult:
    __slots__ = ("evaluation", "warnings")

    def __init__(self, evaluation: LLMEvaluation, warnings: list[str]) -> None:
        self.evaluation = evaluation
        self.warnings   = warnings


def validate_and_normalize(
    raw_llm_output: str,
    active_criteria: list[dict],
    supplier_name: str,
) -> ValidationResult:
    """
    Parse, validate, and normalise LLM output.

    Args:
        raw_llm_output:  Raw string returned by the LLM.
        active_criteria: List of active criterion dicts from the database.
        supplier_name:   Supplier name used to fill defaults on parse failure.

    Returns:
        ValidationResult with a valid LLMEvaluation and a list of warnings.
    """
    warnings: list[str] = []

    # Step 1 — parse JSON (strip markdown fences if present)
    parsed = _parse_json(raw_llm_output)
    if parsed is None:
        warnings.append(
            "LLM output could not be parsed as JSON. "
            "All criteria defaulted to score 0."
        )
        parsed = {"supplier_name": supplier_name, "criteria": [], "risks": [], "overall_summary": ""}

    # Step 2 — build a Pydantic model (lenient construction)
    parsed.setdefault("supplier_name", supplier_name)
    evaluation = LLMEvaluation.model_validate(parsed)

    # Step 3 — index returned criteria by criterion_id
    returned: dict[int, CriterionResult] = {
        cr.criterion_id: cr for cr in evaluation.criteria
    }

    # Step 4 — ensure every active criterion is represented
    filled_criteria: list[CriterionResult] = []
    for ac in active_criteria:
        cid       = ac["criterion_id"]
        max_score = ac["max_score"]

        if cid not in returned:
            warnings.append(
                f"Criterion '{ac['name']}' (id={cid}) was missing from LLM output; "
                f"defaulted to score 0/{max_score}."
            )
            filled_criteria.append(
                CriterionResult(
                    criterion_id  = cid,
                    score         = 0.0,
                    max_score     = max_score,
                    justification = "Not addressed in proposal.",
                    evidence      = "",
                )
            )
        else:
            cr = returned[cid]
            # Override max_score from DB (authoritative)
            cr.max_score = max_score
            # Clip score to valid range
            if cr.score < 0:
                warnings.append(
                    f"Criterion '{ac['name']}' score {cr.score} clipped to 0."
                )
                cr.score = 0.0
            if cr.score > max_score:
                warnings.append(
                    f"Criterion '{ac['name']}' score {cr.score} exceeds max {max_score}; clipped."
                )
                cr.score = float(max_score)
            filled_criteria.append(cr)

    evaluation.criteria = filled_criteria
    return ValidationResult(evaluation=evaluation, warnings=warnings)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_json(text: str) -> dict | None:
    """Try to extract and parse the first JSON object in text."""
    # Strip markdown code fences
    text = re.sub(r"```(?:json)?", "", text).strip()
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try to extract a {...} block
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return None
