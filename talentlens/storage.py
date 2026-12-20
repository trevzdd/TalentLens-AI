"""Everything the platform saves, in one SQLite file.

* candidates: fields read from the CV (checked by HR), status, vacancy,
  comment, and the original CV file;
* status_history: every status change with its date (used by analytics);
* vacancies: saved job requirements;
* custom_skills: HR's own skills and synonyms.

Each method opens a short connection, so several people can use the app at
the same time. IDs are permanent: C0001... for candidates, V001... for
vacancies; IDs of deleted records are not reused.
"""
from __future__ import annotations

import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

STATUSES = ["Applied", "Screening", "Interview", "Offer", "Hired", "Rejected"]
PIPELINE = STATUSES[:5]  # stages in order; Rejected can follow any of them

CANDIDATE_FIELDS = [
    "id", "name", "position", "email", "phone", "experience", "skills", "languages", "status",
    "source", "vacancy_id", "comment", "file_name", "notes", "added", "updated",
]
EDITABLE_FIELDS = [
    "name", "position", "email", "phone", "experience", "skills", "languages", "status",
    "source", "vacancy_id", "comment",
]
VACANCY_FIELDS = [
    "id", "title", "description", "must_skills", "nice_skills", "languages", "min_experience",
    "state", "created",
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS candidates (
    id TEXT PRIMARY KEY, name TEXT, position TEXT, email TEXT, phone TEXT,
    experience REAL, skills TEXT, languages TEXT, status TEXT, source TEXT,
    vacancy_id TEXT, comment TEXT, file_name TEXT, file_data BLOB, cv_text TEXT,
    notes TEXT, added TEXT, updated TEXT
);
CREATE TABLE IF NOT EXISTS status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, candidate_id TEXT, status TEXT, changed_at TEXT
);
CREATE INDEX IF NOT EXISTS history_candidate ON status_history (candidate_id);
CREATE TABLE IF NOT EXISTS vacancies (
    id TEXT PRIMARY KEY, title TEXT, description TEXT, must_skills TEXT, nice_skills TEXT,
    languages TEXT, min_experience REAL, state TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS custom_skills (name TEXT PRIMARY KEY, synonyms TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER);
INSERT OR IGNORE INTO meta VALUES ('next_candidate', 1);
INSERT OR IGNORE INTO meta VALUES ('next_vacancy', 1);
"""
_COLUMN_TYPES = {"experience": "REAL", "file_data": "BLOB"}
# Stored in the file (PRAGMA user_version). A file with a lower number (new, wiped,
# made by an older version or restored from an old backup) is brought up to date.
SCHEMA_VERSION = 2


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _text(value) -> str:
    if value is None or (isinstance(value, float) and value != value):
        return ""
    return str(value).strip()


def _number(value) -> float:
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if number != number or number < 0 else round(number, 1)


def _digits(phone: str) -> str:
    return re.sub(r"\D", "", phone or "")


class InvalidBackup(ValueError):
    pass


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connect().close()

    def _connect(self) -> sqlite3.Connection:
        """Open the file; create or update the tables if needed (also after it was wiped)."""
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        if db.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(_SCHEMA)
            self._migrate(db)
            db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            db.commit()
        return db

    @staticmethod
    def _migrate(db: sqlite3.Connection) -> None:
        """Add columns that an older version of the file does not have yet."""
        have = {row[1] for row in db.execute("PRAGMA table_info(candidates)")}
        for column in CANDIDATE_FIELDS + ["file_data", "cv_text"]:
            if column not in have:
                db.execute(f"ALTER TABLE candidates ADD COLUMN {column} {_COLUMN_TYPES.get(column, 'TEXT')}")
        if "file" in have:  # version 1 called it "file"
            db.execute("UPDATE candidates SET file_name = file WHERE file_name IS NULL")

    def _next_ids(self, db: sqlite3.Connection, kind: str, n: int) -> list[str]:
        key, prefix, width, table = (
            ("next_candidate", "C", 4, "candidates") if kind == "candidate" else ("next_vacancy", "V", 3, "vacancies")
        )
        start = db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()[0]
        # Never reuse a number already taken (e.g. in a base made by an older version).
        taken = db.execute(
            f"SELECT MAX(CAST(SUBSTR(id, 2) AS INTEGER)) FROM {table} WHERE id LIKE ?", (prefix + "%",)
        ).fetchone()[0]
        start = max(start, (taken or 0) + 1)
        db.execute("UPDATE meta SET value = ? WHERE key = ?", (start + n, key))
        return [f"{prefix}{i:0{width}d}" for i in range(start, start + n)]

    # ============================================================ candidates

    def candidates(self) -> pd.DataFrame:
        """All candidates (without the CV files), oldest first."""
        with closing(self._connect()) as db:
            rows = db.execute(f"SELECT {', '.join(CANDIDATE_FIELDS)} FROM candidates ORDER BY id").fetchall()
        df = pd.DataFrame([dict(r) for r in rows], columns=CANDIDATE_FIELDS)
        df["experience"] = pd.to_numeric(df["experience"], errors="coerce").fillna(0.0).astype(float)
        text_cols = [c for c in CANDIDATE_FIELDS if c != "experience"]
        df[text_cols] = df[text_cols].fillna("")
        return df

    def count(self) -> int:
        with closing(self._connect()) as db:
            return db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]

    def candidate(self, candidate_id: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute(
                f"SELECT {', '.join(CANDIDATE_FIELDS)}, cv_text, file_data IS NOT NULL AS has_file "
                "FROM candidates WHERE id = ?",
                (candidate_id,),
            ).fetchone()
        return {k: ("" if v is None else v) for k, v in dict(row).items()} if row else None

    def cv_file(self, candidate_id: str) -> tuple[str, bytes] | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT file_name, file_data FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        return (row["file_name"], bytes(row["file_data"])) if row and row["file_data"] is not None else None

    @staticmethod
    def _identity_keys(row) -> list[tuple]:
        """What makes two records the same person: email, phone, or name together with file name."""
        keys = []
        email = (row["email"] or "").strip().lower()
        if email:
            keys.append(("email", email))
        phone = _digits(row["phone"] or "")
        if len(phone) >= 10:
            keys.append(("phone", phone))
        keys.append(("name+file", (row["name"] or "").casefold(), (row["file_name"] or "").casefold()))
        return keys

    def _identity_index(self, db: sqlite3.Connection) -> dict[tuple, str]:
        index: dict[tuple, str] = {}
        for r in db.execute("SELECT id, name, email, phone, file_name FROM candidates ORDER BY id"):
            for key in self._identity_keys(r):
                index.setdefault(key, r["id"])
        return index

    def add_candidates(self, rows: list[dict]) -> tuple[list[str], list[tuple[str, str]]]:
        """Save new candidates.

        Each row may have the CANDIDATE_FIELDS plus file_data and cv_text.
        Returns (new IDs, [(name, ID of the existing candidate)] for duplicates).
        """
        added, duplicates = [], []
        stamp = now()
        with closing(self._connect()) as db, db:
            index = self._identity_index(db)  # built once: fast even for thousands of rows
            for raw in rows:
                row = {k: _text(raw.get(k)) for k in CANDIDATE_FIELDS if k not in ("id", "experience")}
                row["experience"] = _number(raw.get("experience"))
                if not row["name"] and not row["skills"]:
                    continue
                keys = self._identity_keys(row)
                existing = next((index[k] for k in keys if k in index), None)
                if existing:
                    duplicates.append((row["name"], existing))
                    continue
                new_id = self._next_ids(db, "candidate", 1)[0]
                row.update(
                    id=new_id,
                    status=row["status"] if row["status"] in STATUSES else "Applied",
                    added=row["added"] or stamp,
                    updated=stamp,
                )
                db.execute(
                    f"INSERT INTO candidates ({', '.join(CANDIDATE_FIELDS)}, file_data, cv_text) "
                    f"VALUES ({', '.join('?' * (len(CANDIDATE_FIELDS) + 2))})",
                    [row[k] for k in CANDIDATE_FIELDS] + [raw.get("file_data"), _text(raw.get("cv_text"))],
                )
                db.execute(
                    "INSERT INTO status_history (candidate_id, status, changed_at) VALUES (?, ?, ?)",
                    (new_id, row["status"], row["added"]),
                )
                for key in keys:
                    index.setdefault(key, new_id)  # duplicates inside the same upload too
                added.append(new_id)
        return added, duplicates

    def update_candidate(self, candidate_id: str, changes: dict) -> None:
        """Change editable fields. A new status is also written to the history."""
        changes = {k: v for k, v in changes.items() if k in EDITABLE_FIELDS}
        if not changes:
            return
        if "experience" in changes:
            changes["experience"] = _number(changes["experience"])
        for key in changes:
            if key != "experience":
                changes[key] = _text(changes[key])
        stamp = now()
        with closing(self._connect()) as db, db:
            old = db.execute("SELECT status FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
            if old is None:
                return
            sets = ", ".join(f"{k} = ?" for k in changes)
            db.execute(f"UPDATE candidates SET {sets}, updated = ? WHERE id = ?", [*changes.values(), stamp, candidate_id])
            new_status = changes.get("status")
            if new_status and new_status != old["status"]:
                db.execute(
                    "INSERT INTO status_history (candidate_id, status, changed_at) VALUES (?, ?, ?)",
                    (candidate_id, new_status, stamp),
                )

    def set_status(self, ids: list[str], status: str, vacancy_id: str | None = None) -> int:
        """Move candidates to a status (and optionally link them to a vacancy)."""
        if status not in STATUSES:
            raise ValueError(f"unknown status {status}")
        changes = {"status": status}
        if vacancy_id:
            changes["vacancy_id"] = vacancy_id
        for candidate_id in ids:
            self.update_candidate(candidate_id, changes)
        return len(ids)

    def delete_candidates(self, ids: list[str]) -> None:
        with closing(self._connect()) as db, db:
            db.executemany("DELETE FROM candidates WHERE id = ?", [(i,) for i in ids])
            db.executemany("DELETE FROM status_history WHERE candidate_id = ?", [(i,) for i in ids])

    def history(self, candidate_id: str | None = None) -> pd.DataFrame:
        """Status changes, oldest first (all candidates, or one)."""
        sql = "SELECT candidate_id, status, changed_at FROM status_history"
        args: tuple = ()
        if candidate_id:
            sql += " WHERE candidate_id = ?"
            args = (candidate_id,)
        with closing(self._connect()) as db:
            rows = db.execute(sql + " ORDER BY changed_at, id", args).fetchall()
        return pd.DataFrame([dict(r) for r in rows], columns=["candidate_id", "status", "changed_at"])

    # ============================================================ vacancies

    def vacancies(self) -> pd.DataFrame:
        with closing(self._connect()) as db:
            rows = db.execute(f"SELECT {', '.join(VACANCY_FIELDS)} FROM vacancies ORDER BY id").fetchall()
        df = pd.DataFrame([dict(r) for r in rows], columns=VACANCY_FIELDS)
        df["min_experience"] = pd.to_numeric(df["min_experience"], errors="coerce").fillna(0.0)
        return df.fillna("")

    def vacancy(self, vacancy_id: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute(f"SELECT {', '.join(VACANCY_FIELDS)} FROM vacancies WHERE id = ?", (vacancy_id,)).fetchone()
        return {k: ("" if v is None else v) for k, v in dict(row).items()} if row else None

    def save_vacancy(self, vacancy: dict) -> str:
        """Create (no id) or update a vacancy. Returns its ID."""
        row = {k: _text(vacancy.get(k)) for k in VACANCY_FIELDS if k not in ("id", "min_experience")}
        row["min_experience"] = _number(vacancy.get("min_experience"))
        row["state"] = row["state"] if row["state"] in ("open", "closed") else "open"
        with closing(self._connect()) as db, db:
            vacancy_id = _text(vacancy.get("id"))
            exists = vacancy_id and db.execute("SELECT 1 FROM vacancies WHERE id = ?", (vacancy_id,)).fetchone()
            if exists:
                keys = [k for k in VACANCY_FIELDS if k not in ("id", "created")]
                db.execute(
                    f"UPDATE vacancies SET {', '.join(f'{k} = ?' for k in keys)} WHERE id = ?",
                    [row[k] for k in keys] + [vacancy_id],
                )
            else:
                vacancy_id = self._next_ids(db, "vacancy", 1)[0]
                row.update(id=vacancy_id, created=row["created"] or now())
                db.execute(
                    f"INSERT INTO vacancies ({', '.join(VACANCY_FIELDS)}) VALUES ({', '.join('?' * len(VACANCY_FIELDS))})",
                    [row[k] for k in VACANCY_FIELDS],
                )
        return vacancy_id

    def delete_vacancy(self, vacancy_id: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM vacancies WHERE id = ?", (vacancy_id,))
            db.execute("UPDATE candidates SET vacancy_id = '' WHERE vacancy_id = ?", (vacancy_id,))

    # ============================================================ custom skills

    def custom_skills(self) -> dict[str, list[str]]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT name, synonyms FROM custom_skills ORDER BY name").fetchall()
        return {r["name"]: [s.strip() for s in (r["synonyms"] or "").split(",") if s.strip()] for r in rows}

    def save_custom_skills(self, skills: dict[str, list[str]]) -> None:
        """Replace the whole list of HR's own skills."""
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM custom_skills")
            db.executemany(
                "INSERT OR REPLACE INTO custom_skills VALUES (?, ?)",
                [(" ".join(name.split()), ", ".join(s.strip() for s in syn if s.strip()))
                 for name, syn in skills.items() if name.strip()],
            )

    # ============================================================ backup

    def backup_bytes(self) -> bytes:
        """A complete copy of the database (with CV files), as one file."""
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "backup.sqlite"
            with closing(self._connect()) as src, closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
            return target.read_bytes()

    def restore_bytes(self, data: bytes) -> int:
        """Replace everything with a backup made by backup_bytes. Returns the number of candidates."""
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "restore.sqlite"
            source.write_bytes(data)
            try:
                with closing(sqlite3.connect(source)) as check:
                    tables = {r[0] for r in check.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            except sqlite3.DatabaseError as error:
                raise InvalidBackup(str(error)) from error
            if "candidates" not in tables:
                raise InvalidBackup("no candidates table")
            with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(self.path, timeout=15)) as dst:
                src.backup(dst)
        return self.count()  # _connect() also brings an older backup up to date
