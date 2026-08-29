-- RFP Evaluation System — SQLite Schema

CREATE TABLE IF NOT EXISTS evaluation_criteria (
    criterion_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT    NOT NULL,
    description    TEXT    NOT NULL,
    weight         REAL    NOT NULL,   -- percentage, e.g. 30.0 means 30%
    max_score      INTEGER NOT NULL DEFAULT 10,
    is_active      INTEGER NOT NULL DEFAULT 1  -- 1=active, 0=inactive
);

CREATE TABLE IF NOT EXISTS rfp_runs (
    rfp_run_id  TEXT    PRIMARY KEY,   -- UUID string
    created_at  TEXT    NOT NULL,      -- ISO-8601 datetime
    status      TEXT    NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending','running','completed','failed'))
);

CREATE TABLE IF NOT EXISTS supplier_results (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    rfp_run_id        TEXT    NOT NULL REFERENCES rfp_runs(rfp_run_id),
    supplier_name     TEXT    NOT NULL,
    submission_date   TEXT    NOT NULL,   -- YYYY-MM-DD
    experience_rating REAL    NOT NULL,   -- e.g. 4.5 out of 5
    absolute_score    REAL,
    ppi               REAL,
    final_rank        INTEGER,
    result_json       TEXT,               -- full JSON blob
    created_at        TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_supplier_results_run
    ON supplier_results(rfp_run_id);
