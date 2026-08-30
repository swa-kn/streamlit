"""
app.py — Streamlit UI for the Agentic RFP Evaluation System

Screens:
  1. ⚙️  Criteria        — view active criteria, weights, max scores
  2. 📤 Supplier Input  — upload PDFs, enter metadata, run evaluation
  3. 🏆 Leaderboard     — ranked table with scores and PPI
  4. 🔍 Scorecard       — per-criterion drill-down with evidence
  5. 📋 Run Details     — RFP_RUN_ID, warnings, tie-break explanation, JSON download
"""
from __future__ import annotations

import json
import os
import sys

import streamlit as st

# ── Path setup (works both locally and on Streamlit Cloud) ─────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import load_env
load_env()

from db import database as db
from tools.red_flag_detector import red_flag_score_label
from db.seed import main as seed_db
from agents.orchestrator import SupplierInput, run_evaluation

# ── Page config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="RFP Evaluation System",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
  .metric-card {
    background: #f0f4f8;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 4px 0;
    border-left: 4px solid #2563eb;
  }
  .rank-badge {
    display: inline-block;
    width: 32px; height: 32px;
    border-radius: 50%;
    background: #2563eb;
    color: white;
    text-align: center;
    line-height: 32px;
    font-weight: bold;
  }
  .rank-1 { background: #f59e0b; }
  .rank-2 { background: #6b7280; }
  .rank-3 { background: #b45309; }
  .warning-box {
    background: #fef3c7;
    border: 1px solid #fbbf24;
    border-radius: 6px;
    padding: 10px 14px;
    margin: 6px 0;
  }
  .evidence-box {
    background: #eff6ff;
    border-left: 3px solid #3b82f6;
    padding: 8px 12px;
    border-radius: 4px;
    font-style: italic;
    font-size: 0.9em;
  }
  .rf-high   { background:#fee2e2; border-left:4px solid #dc2626; padding:7px 12px; border-radius:4px; margin:3px 0; font-size:13px; }
  .rf-medium { background:#ffedd5; border-left:4px solid #ea580c; padding:7px 12px; border-radius:4px; margin:3px 0; font-size:13px; }
  .rf-low    { background:#fef9c3; border-left:4px solid #ca8a04; padding:7px 12px; border-radius:4px; margin:3px 0; font-size:13px; }
</style>
""", unsafe_allow_html=True)


# ── Bootstrap DB ───────────────────────────────────────────────────────────
@st.cache_resource
def init_db():
    seed_db()

init_db()


# ── Sidebar navigation ─────────────────────────────────────────────────────
st.sidebar.title("📊 RFP Evaluator")
st.sidebar.caption("Agentic AI Supplier Ranking")
st.sidebar.markdown("---")

pages = ["⚙️ Criteria", "📤 Supplier Input", "🏆 Leaderboard", "🔍 Scorecard", "📋 Run Details"]
page  = st.sidebar.radio("Navigate", pages)

st.sidebar.markdown("---")
st.sidebar.markdown("**LLM Settings**")

# Remove any leftover mock flag from env
os.environ.pop("MOCK_LLM", None)

provider = st.sidebar.radio(
    "LLM Provider",
    ["OpenAI", "watsonx.ai"],
    help="Choose your LLM backend",
    horizontal=True,
)

# ── OpenAI settings ───────────────────────────────────────────────────────────
if provider == "OpenAI":
    api_key  = st.sidebar.text_input(
        "OpenAI API Key", type="password",
        value=os.getenv("OPENAI_API_KEY", ""),
        help="Leave blank to use OPENAI_API_KEY env var",
    )
    base_url = st.sidebar.text_input(
        "Base URL (optional)",
        value=os.getenv("OPENAI_BASE_URL", ""),
        help="Custom OpenAI-compatible endpoint",
    )
    model = st.sidebar.selectbox(
        "Model",
        ["gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"],
        help="OpenAI model for evaluation",
    )
    wx_project_id = ""

# ── watsonx.ai settings ───────────────────────────────────────────────────────
else:
    api_key = st.sidebar.text_input(
        "IBM Cloud API Key", type="password",
        value=os.getenv("WATSONX_API_KEY", ""),
        help="Your IBM Cloud API key (used to get an IAM token)",
    )
    base_url = st.sidebar.text_input(
        "watsonx URL",
        value=os.getenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com"),
        help="Regional endpoint: us-south / eu-de / jp-tok / au-syd",
    )
    wx_project_id = st.sidebar.text_input(
        "Project ID",
        value=os.getenv("WATSONX_PROJECT_ID", ""),
        help="watsonx.ai Project ID (found in your project settings)",
    )
    model = st.sidebar.selectbox(
        "Model",
        [
            "ibm/granite-3-8b-instruct",
            "ibm/granite-3-2b-instruct",
            "ibm/granite-13b-instruct-v2",
            "meta-llama/llama-3-3-70b-instruct",
            "meta-llama/llama-3-1-8b-instruct",
            "mistralai/mistral-large",
        ],
        help="watsonx foundation model ID",
    )

st.sidebar.markdown("---")
st.sidebar.markdown("**About**")
st.sidebar.caption(
    "Scores are calculated deterministically from validated LLM output. "
    "The LLM judges content only; all arithmetic is performed by the Ranking Tool."
)


# ═══════════════════════════════════════════════════════════════════════════
# SCREEN 1 — CRITERIA
# ═══════════════════════════════════════════════════════════════════════════
if page == "⚙️ Criteria":
    st.title("⚙️ Evaluation Criteria")
    st.markdown(
        "Active criteria are loaded from the database at evaluation time. "
        "Weights of all active criteria must total **100%**."
    )

    import pandas as pd

    all_criteria = db.get_all_criteria()
    if not all_criteria:
        st.warning("No criteria found. Run `python db/seed.py` to seed the database.")
        st.stop()

    active   = [c for c in all_criteria if c["is_active"]]
    inactive = [c for c in all_criteria if not c["is_active"]]

    total_weight = sum(c["weight"] for c in active)
    col1, col2, col3 = st.columns(3)
    col1.metric("Active Criteria",    len(active))
    col2.metric("Total Active Weight", f"{total_weight:.1f}%",
                delta=None if abs(total_weight - 100) < 0.1 else f"{total_weight-100:+.1f}%")
    col3.metric("Inactive Criteria",  len(inactive))

    if abs(total_weight - 100) > 0.1:
        st.warning(f"⚠️ Active criteria weights sum to {total_weight:.1f}% — should be 100%.")

    st.markdown("### Active Criteria")
    for c in active:
        with st.expander(f"**{c['name']}** — Weight: {c['weight']}% | Max Score: {c['max_score']}"):
            st.markdown(f"**Criterion ID:** `{c['criterion_id']}`")
            st.markdown(f"**Description:** {c['description']}")
            st.markdown(f"**Weight:** {c['weight']}%")
            st.markdown(f"**Max Score:** {c['max_score']}")

    if inactive:
        st.markdown("### Inactive Criteria")
        for c in inactive:
            with st.expander(f"~~{c['name']}~~ (inactive)"):
                st.markdown(f"**Description:** {c['description']}")

    # Show as table too
    st.markdown("### All Criteria Table")
    df = pd.DataFrame(all_criteria)[["criterion_id", "name", "weight", "max_score", "is_active"]]
    df.columns = ["ID", "Criterion", "Weight (%)", "Max Score", "Active"]
    df["Active"] = df["Active"].map({1: "✅ Yes", 0: "❌ No"})
    st.dataframe(df, use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════════════════════
# SCREEN 2 — SUPPLIER INPUT
# ═══════════════════════════════════════════════════════════════════════════
elif page == "📤 Supplier Input":
    st.title("📤 Supplier Input")
    st.markdown(
        "Upload supplier RFP PDFs and enter metadata. Click **Evaluate** to run the full "
        "agentic pipeline: extract → evaluate → validate → score → rank → persist."
    )

    active_criteria = db.get_active_criteria()
    if not active_criteria:
        st.error("No active criteria found. Run `python db/seed.py` first.")
        st.stop()

    st.info(f"ℹ️ Evaluation will use **{len(active_criteria)}** active criteria. "
            f"Total weight: {sum(c['weight'] for c in active_criteria):.1f}%")

    uploaded_files = st.file_uploader(
        "Upload supplier RFP PDFs",
        type=["pdf"],
        accept_multiple_files=True,
        help="Upload one PDF per supplier. File name should be identifiable.",
    )

    if not uploaded_files:
        st.info("👆 Upload at least one PDF to continue.")
        st.stop()

    st.markdown(f"**{len(uploaded_files)} file(s) uploaded.** Enter metadata for each supplier below:")

    supplier_inputs_data: list[dict] = []
    all_valid = True

    for i, f in enumerate(uploaded_files):
        with st.expander(f"📄 Supplier {i+1}: {f.name}", expanded=True):
            c1, c2, c3 = st.columns([3, 2, 2])
            with c1:
                name = st.text_input(
                    "Supplier Name *",
                    value=f.name.replace(".pdf", "").replace("_", " "),
                    key=f"name_{i}",
                )
            with c2:
                date = st.date_input(
                    "Submission Date *",
                    key=f"date_{i}",
                )
            with c3:
                exp = st.number_input(
                    "Experience Rating (0–5) *",
                    min_value=0.0, max_value=5.0, value=3.5, step=0.5,
                    key=f"exp_{i}",
                    help="Historical performance/experience score",
                )

            if not name.strip():
                st.error("Supplier name is required.")
                all_valid = False
            else:
                supplier_inputs_data.append({
                    "supplier_name":     name.strip(),
                    "submission_date":   str(date),
                    "experience_rating": float(exp),
                    "pdf_bytes":         f.read(),
                    "filename":          f.name,
                })

    st.markdown("---")

    if not all_valid:
        st.warning("Please fix validation errors above before evaluating.")
        st.stop()

    if len(supplier_inputs_data) < 1:
        st.info("Fill in supplier metadata above.")
        st.stop()

    # ── Duplicate checks ──────────────────────────────────────────────────
    # Check for duplicate filenames
    seen_filenames = {}
    for s in supplier_inputs_data:
        fn = s["filename"]
        if fn in seen_filenames:
            st.error(
                f"❌ Duplicate file detected: **{fn}** is uploaded more than once. "
                f"Each supplier must have a unique PDF file."
            )
            all_valid = False
        seen_filenames[fn] = True

    # Check for duplicate supplier names
    seen_names = {}
    for s in supplier_inputs_data:
        nm = s["supplier_name"].lower()
        if nm in seen_names:
            st.error(
                f"❌ Duplicate supplier name: **{s['supplier_name']}** appears more than once. "
                f"Each supplier must have a unique name."
            )
            all_valid = False
        seen_names[nm] = True

    if not all_valid:
        st.warning("Please fix the duplicate errors above before evaluating.")
        st.stop()

    run_button = st.button(
        f"🚀 Evaluate {len(supplier_inputs_data)} Supplier(s)",
        type="primary",
        disabled=not all_valid,
    )

    if run_button:
        inputs = [
            SupplierInput(
                supplier_name     = s["supplier_name"],
                submission_date   = s["submission_date"],
                experience_rating = s["experience_rating"],
                pdf_bytes         = s["pdf_bytes"],
            )
            for s in supplier_inputs_data
        ]

        progress_bar = st.progress(0, text="Starting evaluation…")
        status_area  = st.empty()
        step_count   = len(inputs) * 4 + 6   # rough step total
        step_idx     = [0]

        def update_progress(msg: str) -> None:
            step_idx[0] += 1
            pct = min(int(step_idx[0] / step_count * 100), 95)
            progress_bar.progress(pct, text=msg)
            status_area.info(f"⏳ {msg}")

        try:
            run_result = run_evaluation(
                supplier_inputs   = inputs,
                model             = model,
                api_key           = api_key or None,
                base_url          = base_url or None,
                provider          = "watsonx" if provider == "watsonx.ai" else "openai",
                wx_project_id     = wx_project_id or None,
                progress_callback = update_progress,
            )
        except Exception as exc:
            progress_bar.progress(100, text="Error")
            st.error(f"❌ Evaluation failed: {exc}")
            st.stop()

        progress_bar.progress(100, text="Complete!")
        status_area.success(f"✅ Evaluation complete! RFP Run ID: `{run_result.rfp_run_id}`")

        st.session_state["last_run_id"] = run_result.rfp_run_id
        st.session_state["last_run"]    = run_result

        st.markdown("---")
        st.success(
            f"**{len(run_result.suppliers)} suppliers evaluated and ranked.** "
            "Navigate to **🏆 Leaderboard** to see results."
        )

        if run_result.all_warnings:
            st.markdown("### ⚠️ Validation Warnings")
            for w in run_result.all_warnings:
                st.markdown(f'<div class="warning-box">⚠️ {w}</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# SCREEN 3 — LEADERBOARD
# ═══════════════════════════════════════════════════════════════════════════
elif page == "🏆 Leaderboard":
    st.title("🏆 Supplier Leaderboard")

    # Fetch all runs and let user pick one
    all_runs = db.get_rfp_runs()
    if not all_runs:
        st.info("No evaluation runs found. Go to **📤 Supplier Input** to run an evaluation.")
        st.stop()

    run_options = {
        f"Run {r['rfp_run_id'][:8]}… — {r['created_at'][:19]} ({r['status']})": r["rfp_run_id"]
        for r in all_runs
    }
    selected_label = st.selectbox("Select RFP Run", list(run_options.keys()))
    run_id         = run_options[selected_label]
    results        = db.get_results_for_run(run_id)

    if not results:
        st.warning("No results found for this run.")
        st.stop()

    st.markdown(f"**RFP Run ID:** `{run_id}`  |  **Suppliers evaluated:** {len(results)}")
    st.markdown("---")

    import pandas as pd

    rank_colors = {1: "#f59e0b", 2: "#9ca3af", 3: "#b45309"}

    for r in results:
        rank      = r["final_rank"]
        color     = rank_colors.get(rank, "#2563eb")
        score_pct = r["absolute_score"]
        ppi       = r["ppi"]

        rj_r     = r.get("result_json") or {}
        rf_score = rj_r.get("red_flag_score", 0)
        col_rank, col_info, col_score, col_ppi, col_meta, col_rf = st.columns([1, 3, 2, 2, 2, 2])

        with col_rank:
            st.markdown(
                f'<div class="rank-badge rank-{rank}" style="background:{color}; '
                f'width:40px;height:40px;font-size:18px;line-height:40px;">{rank}</div>',
                unsafe_allow_html=True,
            )

        with col_info:
            st.markdown(f"**{r['supplier_name']}**")
            summary = (r.get("result_json") or {}).get("overall_summary", "")
            if summary:
                st.caption(summary[:120] + ("…" if len(summary) > 120 else ""))

        with col_score:
            st.metric("Absolute Score", f"{score_pct:.2f}%")

        with col_ppi:
            st.metric("PPI", f"{ppi:.2f}")

        with col_meta:
            st.markdown(f"📅 {r['submission_date']}")
            st.markdown(f"⭐ Exp: {r['experience_rating']}")

        with col_rf:
            st.metric("🚩 Red Flags", red_flag_score_label(rf_score))

        st.markdown("---")

    # Compact table view
    st.markdown("### Summary Table")
    df_data = []
    for r in results:
        df_data.append({
            "Rank":               r["final_rank"],
            "Supplier":           r["supplier_name"],
            "Absolute Score (%)": f"{r['absolute_score']:.2f}",
            "PPI":                f"{r['ppi']:.2f}",
            "Submission Date":    r["submission_date"],
            "Exp. Rating":        r["experience_rating"],
        })
    st.dataframe(pd.DataFrame(df_data), use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════════════════════
# SCREEN 4 — SCORECARD
# ═══════════════════════════════════════════════════════════════════════════
elif page == "🔍 Scorecard":
    st.title("🔍 Detailed Scorecard")
    st.markdown("Drill into each supplier's criterion-level scores, benchmarks, gaps, and evidence.")

    all_runs = db.get_rfp_runs()
    if not all_runs:
        st.info("No runs found. Run an evaluation first.")
        st.stop()

    run_options = {
        f"Run {r['rfp_run_id'][:8]}… — {r['created_at'][:19]}": r["rfp_run_id"]
        for r in all_runs
    }
    selected_label = st.selectbox("Select RFP Run", list(run_options.keys()), key="sc_run")
    run_id         = run_options[selected_label]
    results        = db.get_results_for_run(run_id)

    if not results:
        st.warning("No results for this run.")
        st.stop()

    supplier_options = {r["supplier_name"]: r for r in results}
    selected_supplier = st.selectbox("Select Supplier", list(supplier_options.keys()))
    sup_result = supplier_options[selected_supplier]
    rj         = sup_result.get("result_json", {})

    st.markdown("---")
    # Header metrics
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Final Rank",      f"#{sup_result['final_rank']}")
    c2.metric("Absolute Score",  f"{sup_result['absolute_score']:.2f}%")
    c3.metric("PPI",             f"{sup_result['ppi']:.2f}")
    c4.metric("Experience",      sup_result["experience_rating"])

    st.markdown("---")

    # Overall summary
    if rj.get("overall_summary"):
        st.markdown("### 📝 Overall Summary")
        st.info(rj["overall_summary"])

    # Risks
    if rj.get("risks"):
        st.markdown("### ⚠️ Identified Risks")
        for risk in rj["risks"]:
            st.markdown(f"- {risk}")

    # ── Red Flag Analysis ────────────────────────────────────────────────────
    rf_score   = rj.get("red_flag_score", 0)
    rf_summary = rj.get("red_flag_summary", "")
    rf_flags   = rj.get("red_flags", [])

    st.markdown("### 🚩 Red Flag Analysis")
    st.caption("Scans proposal text for incomplete, vague, or risky language patterns — deterministic Python, no LLM.")
    rf_c1, rf_c2 = st.columns([1, 3])
    rf_c1.metric("Red Flag Score", rf_score,
                 help="HIGH=3pts · MEDIUM=2pts · LOW=1pt")
    rf_c2.info(rf_summary or "No red flag data available.")

    if rf_flags:
        cat_icons = {"VAGUE":"💬","PRICING":"💰","COMPLIANCE":"🔒","TIMELINE":"📅","MISSING":"📭"}
        cats: dict = {}
        for f in rf_flags:
            cats.setdefault(f["category"], []).append(f)
        for cat, items in sorted(cats.items()):
            icon = cat_icons.get(cat, "🚩")
            with st.expander(f"{icon} {cat} — {len(items)} flag(s)"):
                for f in items:
                    css = f"rf-{f['severity'].lower()}"
                    st.markdown(
                        f'<div class="{css}"><strong>[{f["severity"]}]</strong> '
                        f'{f["description"]}<br><code>{f["match"]}</code></div>',
                        unsafe_allow_html=True)
    elif rf_score == 0 and rf_summary:
        st.success("✅ No red flags detected in this proposal.")

    # Per-criterion scorecard
    st.markdown("### 📊 Criterion-Level Scorecard")
    import pandas as pd

    criteria = rj.get("enriched_criteria", [])
    if not criteria:
        st.warning("No criterion detail available for this supplier.")
        st.stop()   # safe here — st.stop() is outside the suppliers loop, before the criteria loop

    for cr in criteria:
        name      = cr.get("criterion_name", f"Criterion {cr.get('criterion_id')}")
        score     = cr.get("score", 0)
        max_s     = cr.get("max_score", 10)
        bench     = cr.get("benchmark", 0)
        gap       = cr.get("gap", 0)
        rel       = cr.get("relative_pct", 0)
        weight    = cr.get("weight", 0)
        just      = cr.get("justification", "")
        evidence  = cr.get("evidence", "")

        score_pct_display = f"{score}/{max_s}"
        gap_color = "🟢" if gap == 0 else ("🟡" if gap >= -2 else "🔴")

        with st.expander(
            f"**{name}** | Score: {score_pct_display} | Benchmark: {bench} | "
            f"Gap: {gap:+.1f} {gap_color} | Rel: {rel:.1f}% | Weight: {weight}%"
        ):
            col_a, col_b, col_c, col_d, col_e = st.columns(5)
            col_a.metric("Score",           f"{score}/{max_s}")
            col_b.metric("Benchmark",       f"{bench}")
            col_c.metric("Gap",             f"{gap:+.1f}", delta_color="normal")
            col_d.metric("Relative %",      f"{rel:.1f}%")
            col_e.metric("Weight",          f"{weight}%")

            # Progress bar for score vs max
            st.progress(score / max_s if max_s > 0 else 0,
                        text=f"Score: {score}/{max_s} ({score/max_s*100:.0f}%)")

            if just:
                st.markdown("**Justification:**")
                st.write(just)
            if evidence:
                st.markdown("**Evidence from Document:**")
                st.markdown(
                    f'<div class="evidence-box">{evidence}</div>',
                    unsafe_allow_html=True,
                )

    # Comparison table across all suppliers for this run
    st.markdown("### 🏁 Criterion Comparison (All Suppliers)")
    all_sups = db.get_results_for_run(run_id)
    comp_rows = []
    for s in all_sups:
        row = {"Supplier": s["supplier_name"], "Rank": s["final_rank"]}
        for cr in (s.get("result_json", {}).get("criteria", []) or []):
            row[cr.get("criterion_name", f"C{cr['criterion_id']}")] = cr.get("score", 0)
        comp_rows.append(row)
    if comp_rows:
        comp_df = pd.DataFrame(comp_rows).sort_values("Rank")
        st.dataframe(comp_df, use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════════════════════
# SCREEN 5 — RUN DETAILS
# ═══════════════════════════════════════════════════════════════════════════
elif page == "📋 Run Details":
    st.title("📋 Run Details")
    st.markdown("View run metadata, validation warnings, tie-break explanation, and download full results.")

    all_runs = db.get_rfp_runs()
    if not all_runs:
        st.info("No runs found.")
        st.stop()

    run_options = {
        f"Run {r['rfp_run_id'][:8]}… — {r['created_at'][:19]} ({r['status']})": r["rfp_run_id"]
        for r in all_runs
    }
    selected_label = st.selectbox("Select RFP Run", list(run_options.keys()), key="rd_run")
    run_id         = run_options[selected_label]
    results        = db.get_results_for_run(run_id)

    if not results:
        st.warning("No results for this run.")
        st.stop()

    st.markdown("---")

    # Run metadata
    st.markdown("### 📌 Run Metadata")
    run_meta = next(r for r in all_runs if r["rfp_run_id"] == run_id)
    col1, col2, col3 = st.columns(3)
    col1.markdown(f"**RFP Run ID:**\n`{run_id}`")
    col2.markdown(f"**Created At:**\n{run_meta['created_at'][:19]}")
    col3.markdown(f"**Status:**\n{run_meta['status']}")

    st.markdown("---")

    # Warnings
    all_warnings = []
    for r in results:
        rj = r.get("result_json", {}) or {}
        for w in rj.get("warnings", []):
            all_warnings.append(f"[{r['supplier_name']}] {w}")

    if all_warnings:
        st.markdown("### ⚠️ Validation Warnings")
        for w in all_warnings:
            st.markdown(f'<div class="warning-box">⚠️ {w}</div>', unsafe_allow_html=True)
    else:
        st.success("✅ No validation warnings — all LLM outputs were clean.")

    st.markdown("---")

    # Tie-break explanation
    st.markdown("### 🔀 Tie-Break Explanation")
    tie_exp = ""
    if results and results[0].get("result_json"):
        tie_exp = results[0]["result_json"].get("tie_break_explanation", "")
    if tie_exp:
        st.markdown(tie_exp)
    else:
        st.markdown(
            "**Tie-break rules applied (in priority order):**\n"
            "1. Higher PPI ranked first\n"
            "2. Earlier submission date ranked higher\n"
            "3. Higher historical experience rating ranked higher\n"
            "4. Supplier name in ascending alphabetical order"
        )
        for r in results:
            st.markdown(
                f"- **Rank {r['final_rank']}**: {r['supplier_name']} "
                f"(PPI={r['ppi']:.2f}, date={r['submission_date']}, exp={r['experience_rating']})"
            )

    st.markdown("---")

    # Full JSON download
    st.markdown("### 📥 Download Complete Results (JSON)")
    export_payload = {
        "rfp_run_id": run_id,
        "created_at": run_meta["created_at"],
        "status":     run_meta["status"],
        "suppliers":  [
            {
                "final_rank":        r["final_rank"],
                "supplier_name":     r["supplier_name"],
                "submission_date":   r["submission_date"],
                "experience_rating": r["experience_rating"],
                "absolute_score":    r["absolute_score"],
                "ppi":               r["ppi"],
                "detail":            r.get("result_json", {}),
            }
            for r in results
        ],
    }
    json_str = json.dumps(export_payload, indent=2)
    st.download_button(
        label     = "⬇️ Download Full Run JSON",
        data      = json_str,
        file_name = f"rfp_run_{run_id[:8]}.json",
        mime      = "application/json",
    )

    # Preview
    with st.expander("👀 Preview JSON"):
        st.code(json_str[:3000] + ("\n…[truncated]" if len(json_str) > 3000 else ""), language="json")
