"""
agents/orchestrator.py
Orchestrator Agent — controls the full RFP evaluation workflow.

Step-by-step flow:
  1.  Load active criteria from SQLite.
  2.  Create an RFP run record (status=running).
  3.  For each supplier:
      a. Extract PDF text  (Document Tool)
      b. Call the LLM      (Evaluation Agent)
      c. Validate + normalise output  (Validation Tool)
      d. Build a criteria_results list
  4.  Compute absolute weighted scores  (Ranking Tool)
  5.  Compute per-criterion benchmarks  (Ranking Tool)
  6.  Enrich every supplier with criterion metrics + PPI  (Ranking Tool)
  7.  Rank suppliers with deterministic tie-breaks  (Ranking Tool)
  8.  Persist results to SQLite.
  9.  Update run status to completed.
  10. Return a RunResult object.

The LLM judges proposal content only.
All arithmetic, benchmarking, tie-breaks, and ranking are done by the Ranking Tool.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Optional

from db import database as db
from tools.pdf_tool import extract_text
from tools.validation_tool import validate_and_normalize
from tools.ranking_tool import (
    compute_absolute_score,
    compute_benchmarks,
    compute_criterion_metrics,
    compute_ppi,
    rank_suppliers,
    build_tie_break_explanation,
)
from agents.evaluation_agent import evaluate_supplier
from tools.red_flag_detector import scan_for_red_flags


# ── Data classes ──────────────────────────────────────────────────────────────

@dataclass
class SupplierInput:
    """User-supplied metadata + raw PDF bytes for one supplier."""
    supplier_name:     str
    submission_date:   str        # YYYY-MM-DD
    experience_rating: float      # e.g. 4.5
    pdf_bytes:         bytes


@dataclass
class SupplierRunResult:
    """Complete result for one supplier in a run."""
    supplier_name:     str
    submission_date:   str
    experience_rating: float
    absolute_score:    float
    ppi:               float
    final_rank:        int
    criteria:          list[dict]
    risks:             list[str]
    overall_summary:   str
    warnings:          list[str]
    llm_raw_output:    str


@dataclass
class RunResult:
    """Aggregated result for an entire evaluation run."""
    rfp_run_id:          str
    created_at:          str
    suppliers:           list[SupplierRunResult] = field(default_factory=list)
    tie_break_explanation: str = ""
    all_warnings:        list[str] = field(default_factory=list)
    status:              str = "completed"


# ── Orchestrator ──────────────────────────────────────────────────────────────

def run_evaluation(
    supplier_inputs: list[SupplierInput],
    model: str = "gpt-4o-mini",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    provider: str = "openai",
    wx_project_id: Optional[str] = None,
    progress_callback=None,          # callable(step: str) for UI progress updates
) -> RunResult:
    """
    Execute the full RFP evaluation pipeline.

    Args:
        supplier_inputs:   List of SupplierInput (one per uploaded PDF).
        model:             LLM model identifier.
        api_key:           API key (OpenAI key or IBM Cloud API key for watsonx).
        base_url:          Custom base URL (OpenAI endpoint or watsonx URL).
        provider:          "openai" or "watsonx".
        wx_project_id:     watsonx Project ID (required when provider="watsonx").
        progress_callback: Optional callable receiving a status message string.

    Returns:
        RunResult with all scored, ranked suppliers.
    """
    def _progress(msg: str) -> None:
        if progress_callback:
            progress_callback(msg)

    # ── Step 1: Load active criteria ─────────────────────────────────────────
    _progress("Loading active evaluation criteria from database…")
    active_criteria = db.get_active_criteria()
    if not active_criteria:
        raise ValueError(
            "No active evaluation criteria found. Run db/seed.py first."
        )

    # ── Step 2: Create run record ─────────────────────────────────────────────
    rfp_run_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    db.create_rfp_run(rfp_run_id, created_at)
    _progress(f"RFP run created: {rfp_run_id}")

    all_warnings: list[str] = []
    intermediate: list[dict] = []   # holds per-supplier data before ranking

    # ── Steps 3a-3d: Evaluate each supplier ──────────────────────────────────
    for idx, sup_input in enumerate(supplier_inputs, start=1):
        prefix = f"[{idx}/{len(supplier_inputs)}] {sup_input.supplier_name}"

        # 3a — Extract PDF text
        _progress(f"{prefix}: Extracting PDF text…")
        proposal_text = extract_text(sup_input.pdf_bytes)

        # 3a.2 — Red flag scan (deterministic Python, no LLM)
        _progress(f"{prefix}: Scanning for red flags…")
        rf_result = scan_for_red_flags(proposal_text, sup_input.supplier_name)

        # 3b — Call LLM
        _progress(f"{prefix}: Calling LLM for evaluation…")
        llm_raw = evaluate_supplier(
            supplier_name    = sup_input.supplier_name,
            proposal_text    = proposal_text,
            active_criteria  = active_criteria,
            model            = model,
            api_key          = api_key,
            base_url         = base_url,
            provider         = provider,
            wx_project_id    = wx_project_id,
        )

        # 3c-3d — Validate and normalise
        _progress(f"{prefix}: Validating LLM output…")
        val_result = validate_and_normalize(
            raw_llm_output  = llm_raw,
            active_criteria = active_criteria,
            supplier_name   = sup_input.supplier_name,
        )
        if val_result.warnings:
            for w in val_result.warnings:
                all_warnings.append(f"[{sup_input.supplier_name}] {w}")

        criteria_results = [
            {
                "criterion_id":  cr.criterion_id,
                "score":         cr.score,
                "max_score":     cr.max_score,
                "justification": cr.justification,
                "evidence":      cr.evidence,
            }
            for cr in val_result.evaluation.criteria
        ]

        intermediate.append({
            "supplier_name":     sup_input.supplier_name,
            "submission_date":   sup_input.submission_date,
            "experience_rating": sup_input.experience_rating,
            "criteria_results":  criteria_results,
            "risks":             val_result.evaluation.risks,
            "overall_summary":   val_result.evaluation.overall_summary,
            "llm_raw_output":    llm_raw,
            "warnings":          val_result.warnings,
            "red_flags":         [vars(f) for f in rf_result.red_flags],
            "red_flag_score":    rf_result.red_flag_score,
            "red_flag_summary":  rf_result.summary,
        })

    # ── Step 4: Absolute weighted scores ─────────────────────────────────────
    _progress("Computing absolute weighted scores…")
    for sup in intermediate:
        sup["absolute_score"] = compute_absolute_score(
            sup["criteria_results"], active_criteria
        )

    # ── Step 5: Benchmarks ────────────────────────────────────────────────────
    _progress("Computing peer benchmarks…")
    benchmarks = compute_benchmarks(intermediate, active_criteria)

    # ── Step 6: Criterion metrics + PPI ──────────────────────────────────────
    _progress("Computing criterion gaps, relative performance, and PPI…")
    for sup in intermediate:
        sup["enriched_criteria"] = compute_criterion_metrics(
            sup["criteria_results"], benchmarks, active_criteria
        )
        sup["ppi"] = compute_ppi(sup["enriched_criteria"])

    # ── Step 7: Rank suppliers ────────────────────────────────────────────────
    _progress("Ranking suppliers with tie-break rules…")
    ranked = rank_suppliers(intermediate)
    tie_explanation = build_tie_break_explanation(ranked)

    # ── Step 8-9: Persist and update status ───────────────────────────────────
    _progress("Persisting results to database…")
    supplier_run_results: list[SupplierRunResult] = []

    for sup in ranked:
        result_payload = {
            "rfp_run_id":        rfp_run_id,
            "supplier_name":     sup["supplier_name"],
            "submission_date":   sup["submission_date"],
            "experience_rating": sup["experience_rating"],
            "absolute_score":    sup["absolute_score"],
            "ppi":               sup["ppi"],
            "final_rank":        sup["final_rank"],
            "criteria":          sup["enriched_criteria"],
            "risks":             sup["risks"],
            "overall_summary":   sup["overall_summary"],
            "warnings":          sup["warnings"],
            "benchmarks":        benchmarks,
            "tie_break_explanation": tie_explanation,
            "red_flags":        sup.get("red_flags", []),
            "red_flag_score":   sup.get("red_flag_score", 0),
            "red_flag_summary": sup.get("red_flag_summary", ""),
        }

        db.save_supplier_result(
            rfp_run_id        = rfp_run_id,
            supplier_name     = sup["supplier_name"],
            submission_date   = sup["submission_date"],
            experience_rating = sup["experience_rating"],
            absolute_score    = sup["absolute_score"],
            ppi               = sup["ppi"],
            final_rank        = sup["final_rank"],
            result_json       = result_payload,
        )

        supplier_run_results.append(
            SupplierRunResult(
                supplier_name     = sup["supplier_name"],
                submission_date   = sup["submission_date"],
                experience_rating = sup["experience_rating"],
                absolute_score    = sup["absolute_score"],
                ppi               = sup["ppi"],
                final_rank        = sup["final_rank"],
                criteria          = sup["enriched_criteria"],
                risks             = sup["risks"],
                overall_summary   = sup["overall_summary"],
                warnings          = sup["warnings"],
                llm_raw_output    = sup["llm_raw_output"],
            )
        )

    db.update_rfp_run_status(rfp_run_id, "completed")
    _progress("Evaluation complete!")

    return RunResult(
        rfp_run_id            = rfp_run_id,
        created_at            = created_at,
        suppliers             = supplier_run_results,
        tie_break_explanation = tie_explanation,
        all_warnings          = all_warnings,
        status                = "completed",
    )
