"""
db/seed.py
Creates the SQLite database, applies the schema, and seeds evaluation criteria.
Run once before starting the application:
    python db/seed.py
"""
import os
import sqlite3

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH    = os.path.join(BASE_DIR, "rfp_eval.db")
SCHEMA_SQL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")

# ── Seed data ─────────────────────────────────────────────────────────────────
CRITERIA = [
    (
        "Technical Capability",
        "Evaluate the proposed architecture, system integrations, scalability approach, "
        "and overall technical fit for the stated requirements.",
        30.0, 10, 1,
    ),
    (
        "Implementation Plan",
        "Assess the proposed timeline, milestone structure, team staffing plan, "
        "and risk mitigation approach.",
        20.0, 10, 1,
    ),
    (
        "Commercial Value",
        "Review pricing clarity, total cost of ownership, cost assumptions, "
        "and value-for-money positioning.",
        20.0, 10, 1,
    ),
    (
        "Security & Compliance",
        "Examine security controls, relevant certifications, privacy policies, "
        "regulatory compliance, and auditability.",
        20.0, 10, 1,
    ),
    (
        "Support & Experience",
        "Evaluate the support model, SLA commitments, comparable project references, "
        "and depth of relevant experience.",
        10.0, 10, 1,
    ),
]


def main() -> None:
    with open(SCHEMA_SQL, "r") as fh:
        schema = fh.read()

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    # Apply schema
    cur.executescript(schema)

    # Only seed if table is empty
    cur.execute("SELECT COUNT(*) FROM evaluation_criteria")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO evaluation_criteria (name, description, weight, max_score, is_active) "
            "VALUES (?, ?, ?, ?, ?)",
            CRITERIA,
        )
        print(f"Seeded {len(CRITERIA)} evaluation criteria.")
    else:
        print("Criteria already present — skipping seed.")

    conn.commit()
    conn.close()
    print(f"Database ready at: {DB_PATH}")


if __name__ == "__main__":
    main()
