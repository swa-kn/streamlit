"""
db/database.py
Central database access layer for the RFP Evaluation system.
All SQL lives here; no other module touches SQLite directly.
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Generator

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH  = os.path.join(BASE_DIR, "rfp_eval.db")


@contextmanager
def get_conn() -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection with row_factory set to Row."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ── Criteria ──────────────────────────────────────────────────────────────────

def get_active_criteria() -> list[dict]:
    """Return all active evaluation criteria ordered by criterion_id."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM evaluation_criteria WHERE is_active = 1 ORDER BY criterion_id"
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_criteria() -> list[dict]:
    """Return all criteria (active + inactive)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM evaluation_criteria ORDER BY criterion_id"
        ).fetchall()
    return [dict(r) for r in rows]


def update_criterion(criterion_id: int, **kwargs: Any) -> None:
    """Update one or more fields of a criterion."""
    allowed = {"name", "description", "weight", "max_score", "is_active"}
    fields  = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    values     = list(fields.values()) + [criterion_id]
    with get_conn() as conn:
        conn.execute(
            f"UPDATE evaluation_criteria SET {set_clause} WHERE criterion_id = ?",
            values,
        )


# ── RFP Runs ──────────────────────────────────────────────────────────────────

def create_rfp_run(rfp_run_id: str, created_at: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO rfp_runs (rfp_run_id, created_at, status) VALUES (?, ?, 'running')",
            (rfp_run_id, created_at),
        )


def update_rfp_run_status(rfp_run_id: str, status: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE rfp_runs SET status = ? WHERE rfp_run_id = ?",
            (status, rfp_run_id),
        )


def get_rfp_runs() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM rfp_runs ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


# ── Supplier Results ──────────────────────────────────────────────────────────

def save_supplier_result(
    rfp_run_id: str,
    supplier_name: str,
    submission_date: str,
    experience_rating: float,
    absolute_score: float,
    ppi: float,
    final_rank: int,
    result_json: dict,
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO supplier_results
                (rfp_run_id, supplier_name, submission_date, experience_rating,
                 absolute_score, ppi, final_rank, result_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rfp_run_id,
                supplier_name,
                submission_date,
                experience_rating,
                absolute_score,
                ppi,
                final_rank,
                json.dumps(result_json),
            ),
        )


def get_results_for_run(rfp_run_id: str) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM supplier_results WHERE rfp_run_id = ? ORDER BY final_rank",
            (rfp_run_id,),
        ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        if d.get("result_json"):
            d["result_json"] = json.loads(d["result_json"])
        results.append(d)
    return results


def get_all_runs_with_results() -> list[dict]:
    """Return every run with its supplier results attached."""
    runs = get_rfp_runs()
    for run in runs:
        run["suppliers"] = get_results_for_run(run["rfp_run_id"])
    return runs
