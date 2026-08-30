# Agentic RFP Evaluation & Supplier Ranking

An AI-assisted procurement tool that reads supplier RFP proposals (PDFs), scores them against configurable criteria, benchmarks suppliers against their peers, and produces an explainable ranked leaderboard.

---

## Table of Contents
1. [Architecture](#architecture)
2. [Folder Structure](#folder-structure)
3. [Quick Start](#quick-start)
4. [Environment Variables](#environment-variables)
5. [Formulas](#formulas)
6. [Agentic Workflow](#agentic-workflow)
7. [Scoring & Ranking Rules](#scoring--ranking-rules)
8. [SQLite Schema](#sqlite-schema)
9. [Synthetic Supplier PDFs](#synthetic-supplier-pdfs)
10. [Testing (Mock LLM)](#testing-mock-llm)
11. [Streamlit Community Cloud Deployment](#streamlit-community-cloud-deployment)
12. [Assumptions & Limitations](#assumptions--limitations)

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         Streamlit UI (app.py)                         │
│  ┌────────────┐ ┌──────────────┐ ┌────────────┐ ┌────────────────┐  │
│  │  Criteria  │ │Supplier Input│ │ Leaderboard│ │   Scorecard    │  │
│  └────────────┘ └──────────────┘ └────────────┘ └────────────────┘  │
└─────────────────────────┬────────────────────────────────────────────┘
                           │ calls
┌─────────────────────────▼──────────────────────────────────────────┐
│                    Orchestrator Agent                                │
│  (orchestrator.py — coordinates all tools and agents in sequence)   │
└─────┬──────────┬──────────────┬──────────────┬───────────────────┘
      │          │              │              │
  Document   Evaluation    Validation      Ranking
   Tool        Agent          Tool           Tool
(pdf_tool)  (evaluation   (validation    (ranking_tool
             _agent.py)     _tool.py)       .py)
      │          │              │              │
   Extract    LLM call     Pydantic       Deterministic
   PDF text   + JSON       schema         arithmetic:
              output       validation,    scores, PPI,
                           normalization  tie-breaks,
                                          ranks
                                │
                          SQLite Database
                          (database.py)
```

**Key principle:** The LLM judges proposal *content*. All arithmetic, benchmarking, tie-breaks, and ranking are performed by deterministic Python — never by the LLM.

---

## Folder Structure

```
rfp_evaluator/
├── app.py                      # Streamlit application entry point
├── generate_pdfs.py            # Creates the 4 synthetic supplier PDFs
├── requirements.txt
├── .env.example
├── sample_run.json             # Sample exported run result
│
├── agents/
│   ├── __init__.py
│   ├── evaluation_agent.py     # LLM prompt builder + caller
│   └── orchestrator.py        # Master workflow controller
│
├── tools/
│   ├── __init__.py
│   ├── pdf_tool.py             # PDF text extraction (PyMuPDF + pypdf fallback)
│   ├── validation_tool.py      # Pydantic schema validation + normalisation
│   └── ranking_tool.py        # All scoring, benchmarking, PPI, ranking
│
├── db/
│   ├── schema.sql              # SQLite DDL
│   ├── seed.py                 # Creates DB and seeds evaluation criteria
│   └── database.py            # All SQL queries (single source of truth)
│
└── pdfs/                       # Generated synthetic RFP PDFs
    ├── Apex_Systems_RFP.pdf
    ├── BrightPath_Tech_RFP.pdf
    ├── NexaWorks_RFP.pdf
    └── Orbit_Digital_RFP.pdf
```

---

## Quick Start

### Prerequisites
- Python 3.10+
- OpenAI API key (or use Mock LLM mode for testing)

### Installation

```bash
# 1. Clone / copy the project
cd rfp_evaluator

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# Edit .env and set OPENAI_API_KEY=sk-...

# 5. Seed the database
python db/seed.py

# 6. Generate synthetic supplier PDFs
python generate_pdfs.py

# 7. Run the Streamlit app
streamlit run app.py
```

Open http://localhost:8501 in your browser.

---

## Environment Variables

### OpenAI

| Variable          | Required | Description                                      |
|-------------------|----------|--------------------------------------------------|
| `OPENAI_API_KEY`  | Yes*     | OpenAI API key for LLM evaluation               |
| `OPENAI_BASE_URL` | No       | Custom OpenAI-compatible endpoint URL            |

### IBM watsonx.ai

| Variable              | Required | Description                                                  |
|-----------------------|----------|--------------------------------------------------------------|
| `WATSONX_API_KEY`     | Yes*     | IBM Cloud API key (used to auto-fetch an IAM Bearer token)   |
| `WATSONX_URL`         | No       | Regional endpoint (default: `https://us-south.ml.cloud.ibm.com`) |
| `WATSONX_PROJECT_ID`  | Yes*     | watsonx.ai Project ID from your project's Manage tab         |

### General

| Variable      | Required | Description                                       |
|---------------|----------|---------------------------------------------------|
| `LLM_PROVIDER`| No       | `openai` (default) or `watsonx` — overridden by the sidebar |
| `MOCK_LLM`    | No       | Set to `true` to bypass LLM (testing mode)        |

*Not required when using Mock LLM mode in the sidebar toggle.

---

## Formulas

### Absolute Weighted Score
```
score_i       = criterion score given by LLM (validated, clipped)
max_score_i   = maximum possible score for criterion i (from DB)
weight_i      = criterion weight percentage (from DB, sums to 100)

absolute_score = Σ (score_i / max_score_i) × weight_i
```
Result is in percentage points (0–100).

### Criterion Benchmark
```
benchmark_i = max(score_i across all suppliers in this run)
```

### Criterion Gap
```
gap_i = supplier_score_i − benchmark_i    (≤ 0; 0 for the benchmark leader)
```

### Relative Performance %
```
relative_i = (supplier_score_i / benchmark_i) × 100
           = 100  when benchmark_i = 0  (safe division guard)
```

### Peer Performance Index (PPI)
```
PPI = Σ (relative_i × weight_i) / Σ weight_i
```
Weighted average of criterion relative-performance percentages.

---

## Agentic Workflow

The 10-step pipeline (see `orchestrator.py`):

| Step | What happens                                          | Module                  |
|------|-------------------------------------------------------|-------------------------|
| 1    | Load active criteria from SQLite                      | `database.py`           |
| 2    | Create RFP run record (status=running)                | `database.py`           |
| 3a   | Extract clean text from each supplier PDF             | `pdf_tool.py`           |
| 3b   | Build dynamic prompt + call LLM for each supplier     | `evaluation_agent.py`   |
| 3c–d | Validate/normalise LLM JSON; fill missing; clip scores| `validation_tool.py`    |
| 4    | Compute absolute weighted scores                      | `ranking_tool.py`       |
| 5    | Compute per-criterion benchmarks                      | `ranking_tool.py`       |
| 6    | Compute criterion gaps, relative %, PPI               | `ranking_tool.py`       |
| 7    | Apply tie-break sort; assign sequential ranks         | `ranking_tool.py`       |
| 8–9  | Persist all results; update run status to completed   | `database.py`           |
| 10   | Return `RunResult` for display                        | `orchestrator.py`       |

---

## Scoring & Ranking Rules

### Validation Rules (applied before scoring)
1. LLM output is stripped of markdown fences, then parsed as JSON.
2. If JSON cannot be parsed, all criteria default to score=0 and a warning is recorded.
3. Each active criterion must appear in the output — missing ones are filled with score=0.
4. Scores < 0 are clipped to 0 (warning recorded).
5. Scores > max_score are clipped to max_score (warning recorded).
6. `max_score` is always taken from the database (LLM value overridden).

### Mandatory Tie-Break Order
When two or more suppliers share the same PPI:
1. **Higher PPI** first
2. **Earlier submission date** (YYYY-MM-DD ascending)
3. **Higher experience rating** first
4. **Supplier name** ascending (alphabetical)

Sequential ranks 1, 2, 3… are assigned only after this stable sort.

---

## SQLite Schema

```sql
-- Configurable evaluation criteria
evaluation_criteria (
    criterion_id, name, description, weight, max_score, is_active
)

-- One record per evaluation batch
rfp_runs (
    rfp_run_id, created_at, status
)

-- Full results per supplier per run
supplier_results (
    id, rfp_run_id, supplier_name, submission_date, experience_rating,
    absolute_score, ppi, final_rank, result_json, created_at
)
```

---

## Synthetic Supplier PDFs

Four 2–4 page fictional proposals are generated by `generate_pdfs.py`:

| Supplier        | Profile                                                                 |
|-----------------|-------------------------------------------------------------------------|
| Apex Systems    | Strong technical design + security; premium price; moderate timeline    |
| BrightPath Tech | Lowest price + fastest delivery; weak compliance; limited experience    |
| NexaWorks       | Balanced; strongest implementation plan + support model                 |
| Orbit Digital   | Strong experience + references; vague integration plan; medium pricing  |

Each proposal contains: executive summary, proposed solution, implementation timeline, price table, security & compliance, and support model/experience.

---

## Testing (Mock LLM)

To test without an OpenAI API key:
1. Toggle **🧪 Mock LLM** in the sidebar, **or**
2. Set `MOCK_LLM=true` in your `.env` file

The mock evaluator generates deterministic, score-varied responses based on the supplier name hash, producing a realistic spread of results.

---

## Streamlit Community Cloud Deployment

1. Push this folder to a **public GitHub repository**.
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**.
3. Set **Main file path** to `rfp_evaluator/app.py` (or `app.py` if repo root).
4. Add **Secrets** (TOML format):
   ```toml
   OPENAI_API_KEY = "sk-..."
   ```
5. Click **Deploy**.

> **Note:** Streamlit Cloud's ephemeral filesystem resets between sessions. The SQLite database is re-seeded automatically on each cold start via `@st.cache_resource`. For persistent storage in production, migrate to a hosted database (e.g., Supabase, PlanetScale).

---

## Assumptions & Limitations

- The LLM scores are advisory; all final ranking arithmetic is deterministic Python.
- Criteria weights must sum to 100% for scores to be meaningful (validated on the Criteria screen).
- `max_score` for all criteria is currently 10; this can be changed in the database.
- The SQLite database is file-based and suitable for development / demo use.
- PDF extraction quality depends on the PDF being text-based (not scanned images).
- The mock LLM produces the same scores for the same supplier name across runs, making tests reproducible.

### Screenshots

<img width="1725" height="958" alt="image" src="https://github.com/user-attachments/assets/99215c68-a594-4ed4-87b0-720b2a5e9a9b" />
<img width="1726" height="957" alt="image" src="https://github.com/user-attachments/assets/176f77fb-b77a-4cd3-9a95-d1163b5b9c47" />
<img width="1408" height="385" alt="image" src="https://github.com/user-attachments/assets/001b0362-5ecd-4ae7-a452-d8c7f1eae72a" />
<img width="1724" height="958" alt="image" src="https://github.com/user-attachments/assets/7865505f-6756-4539-9b1c-25402d3be7be" />
<img width="1728" height="758" alt="image" src="https://github.com/user-attachments/assets/fef3e5d7-a313-46a5-b78d-3d2f94a7d91c" />
<img width="1728" height="961" alt="image" src="https://github.com/user-attachments/assets/7da7bb40-f8f2-4da0-ae70-9fe1db07f446" />
<img width="1728" height="778" alt="image" src="https://github.com/user-attachments/assets/cb2bd234-9942-45a1-a151-1f5a4ebaf269" />
<img width="1728" height="959" alt="image" src="https://github.com/user-attachments/assets/21a7930e-2b75-4f02-93f5-38239534c316" />
<img width="1427" height="787" alt="image" src="https://github.com/user-attachments/assets/cda3e7dd-75d9-4227-afe0-cfbde61580d8" />








