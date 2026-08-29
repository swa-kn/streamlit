"""
tools/ranking_tool.py
Ranking Tool — deterministic scoring, benchmarking, PPI, and tie-break ranking.

This module NEVER calls the LLM. All arithmetic is performed here.

Formulas:
  Absolute weighted score   = sum( (score / max_score) * weight ) for active criteria
  Criterion benchmark       = max valid score observed across all suppliers for that criterion
  Criterion gap             = supplier score - benchmark score  (≤ 0; 0 for the leader)
  Relative performance %    = (score / benchmark) * 100  (100 when benchmark = 0)
  PPI                       = weighted average of criterion relative-performance percentages
                              using criterion weight as the weight in the average

Tie-break order (descending priority):
  1. Higher PPI
  2. Earlier submission date (YYYY-MM-DD string sort ascending)
  3. Higher historical experience rating
  4. Supplier name ascending (alphabetical)
"""
from __future__ import annotations

from typing import Any


def compute_absolute_score(
    criteria_results: list[dict],
    active_criteria: list[dict],
) -> float:
    """
    Calculate the absolute weighted score for one supplier.

    Args:
        criteria_results: List of dicts with keys criterion_id, score, max_score.
        active_criteria:  List of active criterion dicts from the database.

    Returns:
        Float in the range [0, 100].
    """
    lookup = {cr["criterion_id"]: cr for cr in criteria_results}
    total  = 0.0
    for ac in active_criteria:
        cid   = ac["criterion_id"]
        cr    = lookup.get(cid)
        if cr is None:
            continue
        max_s  = ac["max_score"]
        weight = ac["weight"]
        if max_s > 0:
            total += (cr["score"] / max_s) * weight
    return round(total, 4)


def compute_benchmarks(
    all_supplier_data: list[dict],
    active_criteria: list[dict],
) -> dict[int, float]:
    """
    Find the highest valid score per criterion across all suppliers.

    Args:
        all_supplier_data: Each element is a dict with key 'criteria_results'
                           (list of dicts with criterion_id and score).
        active_criteria:   Active criterion dicts.

    Returns:
        Dict mapping criterion_id -> benchmark_score.
    """
    benchmarks: dict[int, float] = {}
    for ac in active_criteria:
        cid = ac["criterion_id"]
        scores = []
        for supplier in all_supplier_data:
            for cr in supplier.get("criteria_results", []):
                if cr["criterion_id"] == cid:
                    scores.append(cr["score"])
        benchmarks[cid] = max(scores) if scores else 0.0
    return benchmarks


def compute_criterion_metrics(
    criteria_results: list[dict],
    benchmarks: dict[int, float],
    active_criteria: list[dict],
) -> list[dict]:
    """
    Enrich each criterion result with benchmark, gap, and relative %.

    Returns:
        List of enriched criterion dicts.
    """
    lookup = {cr["criterion_id"]: cr for cr in criteria_results}
    enriched = []
    for ac in active_criteria:
        cid   = ac["criterion_id"]
        cr    = dict(lookup.get(cid, {
            "criterion_id":  cid,
            "score":         0.0,
            "max_score":     ac["max_score"],
            "justification": "",
            "evidence":      "",
        }))
        benchmark = benchmarks.get(cid, 0.0)
        gap       = cr["score"] - benchmark
        rel_pct   = (cr["score"] / benchmark * 100) if benchmark > 0 else 100.0

        cr["criterion_name"]       = ac["name"]
        cr["weight"]               = ac["weight"]
        cr["benchmark_score"]      = benchmark
        cr["criterion_gap"]        = round(gap, 4)
        cr["relative_performance"] = round(rel_pct, 4)
        enriched.append(cr)
    return enriched


def compute_ppi(enriched_criteria: list[dict]) -> float:
    """
    Compute the weighted Peer Performance Index.

    PPI = sum(relative_performance * weight) / sum(weight)
    where weight is the criterion weight percentage.
    """
    total_weight    = sum(cr["weight"] for cr in enriched_criteria)
    if total_weight == 0:
        return 0.0
    weighted_sum    = sum(
        cr["relative_performance"] * cr["weight"]
        for cr in enriched_criteria
    )
    return round(weighted_sum / total_weight, 4)


def rank_suppliers(suppliers: list[dict]) -> list[dict]:
    """
    Apply the mandatory tie-break sort and assign sequential ranks.

    Each supplier dict must have:
        ppi, submission_date (YYYY-MM-DD), experience_rating, supplier_name

    Tie-break order:
        1) Higher PPI first
        2) Earlier submission date (ascending string sort)
        3) Higher experience rating
        4) Supplier name ascending

    Returns:
        Sorted list with 'final_rank' (1-based) added to each dict.
    """
    sorted_suppliers = sorted(
        suppliers,
        key=lambda s: (
            -s["ppi"],
            s["submission_date"],
            -s["experience_rating"],
            s["supplier_name"].lower(),
        ),
    )
    for rank, supplier in enumerate(sorted_suppliers, start=1):
        supplier["final_rank"] = rank
    return sorted_suppliers


def build_tie_break_explanation(suppliers: list[dict]) -> str:
    """
    Return a human-readable explanation of the tie-break ordering.
    """
    lines = ["**Tie-break rules applied (in priority order):**",
             "1. Higher PPI (Peer Performance Index) ranked first",
             "2. Earlier submission date ranked higher",
             "3. Higher historical experience rating ranked higher",
             "4. Supplier name in ascending alphabetical order",
             "",
             "**Final order:**"]
    for s in sorted(suppliers, key=lambda x: x["final_rank"]):
        lines.append(
            f"  Rank {s['final_rank']}: {s['supplier_name']} "
            f"(PPI={s['ppi']:.2f}, date={s['submission_date']}, "
            f"exp={s['experience_rating']})"
        )
    return "\n".join(lines)
