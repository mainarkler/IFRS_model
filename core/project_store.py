"""Local SQLite persistence for projects, source documents and reviewed facts."""
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS projects (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, company TEXT, created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
 file_path TEXT NOT NULL, file_name TEXT NOT NULL, sha256 TEXT, pages INTEGER,
 imported_at TEXT NOT NULL, UNIQUE(project_id, file_path)
);
CREATE TABLE IF NOT EXISTS facts (
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
 document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
 metric TEXT NOT NULL, label_raw TEXT, value TEXT, period_start TEXT, period_end TEXT,
 period_type TEXT, currency TEXT, source_unit TEXT, multiplier TEXT, normalized_value TEXT,
 page INTEGER, source_text TEXT, status TEXT NOT NULL DEFAULT 'needs_review',
 confidence TEXT, notes TEXT, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_facts_project_metric ON facts(project_id, metric);
"""


class ProjectStore:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def create_project(self, name, company=None):
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as db:
            cur = db.execute("INSERT INTO projects(name,company,created_at,updated_at) VALUES(?,?,?,?)",
                             (name, company, now, now))
            return cur.lastrowid

    def list_projects(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM projects ORDER BY updated_at DESC")]

    def add_document(self, project_id, file_path, sha256=None, pages=None):
        path = Path(file_path)
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as db:
            cur = db.execute("""INSERT INTO documents(project_id,file_path,file_name,sha256,pages,imported_at)
                VALUES(?,?,?,?,?,?) ON CONFLICT(project_id,file_path) DO UPDATE SET
                sha256=excluded.sha256,pages=excluded.pages RETURNING id""",
                (project_id, str(path), path.name, sha256, pages, now))
            return cur.fetchone()["id"]

    def save_fact(self, project_id, fact, document_id=None):
        now = datetime.now(timezone.utc).isoformat()
        fields = ("metric label_raw value period_start period_end period_type currency source_unit "
                  "multiplier normalized_value page source_text status confidence notes").split()
        values = [str(getattr(fact, f)) if getattr(fact, f) is not None else None for f in fields]
        with self.connect() as db:
            cur = db.execute("""INSERT INTO facts(project_id,document_id,metric,label_raw,value,
                period_start,period_end,period_type,currency,source_unit,multiplier,normalized_value,
                page,source_text,status,confidence,notes,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [project_id, document_id] + values + [now])
            return cur.lastrowid

    def facts(self, project_id, status=None):
        sql, args = "SELECT * FROM facts WHERE project_id=?", [project_id]
        if status:
            sql += " AND status=?"; args.append(status)
        sql += " ORDER BY document_id,page,id"
        with self.connect() as db:
            return [dict(r) for r in db.execute(sql, args)]
