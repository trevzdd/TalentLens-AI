"""The saved candidate base: a small SQLite file next to the app.

Each candidate gets a permanent ID (C0001, C0002, ...). IDs of deleted
candidates are not reused. Every function opens its own short connection,
so several people can use the app at once.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

from data import REQUIRED_COLUMNS

COLUMNS = REQUIRED_COLUMNS + ["File", "Notes", "Added"]
_DB_FIELDS = ["id", "name", "experience", "skills", "languages", "status", "source", "file", "notes", "added"]
_ID = re.compile(r"^C(\d+)$")


def _clean_row(row: pd.Series) -> dict:
    """Column name -> value, with missing text as '' and experience as a number."""
    out = {}
    for col in COLUMNS:
        value = row.get(col, "")
        if col == "Experience":
            value = pd.to_numeric(value, errors="coerce")
            out[col] = 0.0 if pd.isna(value) else float(value)
        else:
            out[col] = "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value).strip()
    return out


def _key(row: dict) -> tuple:
    """Two rows with this same key are treated as the same candidate."""
    return (row["Name"].casefold(), row["File"].casefold(), row["Skills"].casefold())


class CandidateBase:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connect().close()

    def _connect(self) -> sqlite3.Connection:
        """Open the file, creating the tables if the file is new or was wiped."""
        db = sqlite3.connect(self.path, timeout=10)
        with db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS candidates (
                    id TEXT PRIMARY KEY, name TEXT, experience REAL, skills TEXT,
                    languages TEXT, status TEXT, source TEXT, file TEXT,
                    notes TEXT, added TEXT)"""
            )
            db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER)")
            db.execute("INSERT OR IGNORE INTO meta VALUES ('next_id', 1)")
        return db

    # ------------------------------------------------------------ read

    def load(self) -> pd.DataFrame:
        with closing(self._connect()) as db:
            rows = db.execute(f"SELECT {', '.join(_DB_FIELDS)} FROM candidates").fetchall()
        df = pd.DataFrame(rows, columns=COLUMNS)
        df["Experience"] = pd.to_numeric(df["Experience"]).astype(float)
        order = df["ID"].str.extract(_ID, expand=False).astype(float)
        return df.assign(_o=order).sort_values("_o").drop(columns="_o").reset_index(drop=True)

    def __len__(self) -> int:
        with closing(self._connect()) as db:
            return db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]

    # ------------------------------------------------------------ write

    def _new_ids(self, db: sqlite3.Connection, n: int) -> list[str]:
        start = db.execute("SELECT value FROM meta WHERE key = 'next_id'").fetchone()[0]
        db.execute("UPDATE meta SET value = ? WHERE key = 'next_id'", (start + n,))
        return [f"C{i:04d}" for i in range(start, start + n)]

    @staticmethod
    def _insert(db: sqlite3.Connection, rows: list[dict]) -> None:
        db.executemany(
            f"INSERT OR REPLACE INTO candidates VALUES ({', '.join('?' * len(_DB_FIELDS))})",
            [tuple(r[c] for c in COLUMNS) for r in rows],
        )

    def add(self, df: pd.DataFrame) -> tuple[int, int]:
        """Add new candidates (any ID in df is ignored). Returns (added, skipped as duplicates)."""
        rows = [_clean_row(r) for _, r in df.iterrows()]
        rows = [r for r in rows if r["Name"] or r["Skills"]]
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        with closing(self._connect()) as db, db:
            existing = {
                _key(dict(zip(["Name", "File", "Skills"], r)))
                for r in db.execute("SELECT name, file, skills FROM candidates")
            }
            new = []
            for r in rows:
                if _key(r) not in existing:
                    existing.add(_key(r))
                    new.append(r)
            for r, new_id in zip(new, self._new_ids(db, len(new))):
                r["ID"] = new_id
                r["Status"] = r["Status"] or "Applied"
                r["Added"] = r["Added"] or now
            self._insert(db, new)
        return len(new), len(rows) - len(new)

    def apply_edits(self, before: pd.DataFrame, after: pd.DataFrame) -> dict:
        """Save what changed between two versions of the table.

        Only rows that were edited, deleted or added are written, so candidates
        that someone else added in the meantime are kept.
        """
        before_rows = {r["ID"]: r for r in (_clean_row(x) for _, x in before.iterrows())}
        after_rows = [_clean_row(x) for _, x in after.iterrows()]
        kept_ids = {r["ID"] for r in after_rows if r["ID"] in before_rows}
        deleted = [i for i in before_rows if i not in kept_ids]
        changed = [r for r in after_rows if r["ID"] in before_rows and r != before_rows[r["ID"]]]
        added = [r for r in after_rows if r["ID"] not in before_rows]

        with closing(self._connect()) as db, db:
            db.executemany("DELETE FROM candidates WHERE id = ?", [(i,) for i in deleted])
            self._insert(db, changed)
        n_added = self.add(pd.DataFrame(added, columns=COLUMNS))[0] if added else 0
        return {"changed": len(changed), "deleted": len(deleted), "added": n_added}

    def set_status(self, ids: list[str], status: str) -> int:
        with closing(self._connect()) as db, db:
            cur = db.executemany("UPDATE candidates SET status = ? WHERE id = ?", [(status, i) for i in ids])
            return cur.rowcount

    def replace_all(self, df: pd.DataFrame) -> int:
        """Restore from a backup: the base becomes exactly df. Valid unique IDs are kept."""
        rows = [_clean_row(r) for _, r in df.iterrows()]
        seen, keep, renumber = set(), [], []
        for r in rows:
            if _ID.match(r["ID"]) and r["ID"] not in seen:
                seen.add(r["ID"])
                keep.append(r)
            else:
                renumber.append(r)
        top = max((int(_ID.match(i).group(1)) for i in seen), default=0)
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM candidates")
            db.execute("UPDATE meta SET value = ? WHERE key = 'next_id'", (top + 1,))
            for r, new_id in zip(renumber, self._new_ids(db, len(renumber))):
                r["ID"] = new_id
            for r in keep + renumber:
                r["Status"] = r["Status"] or "Applied"
                r["Added"] = r["Added"] or now
            self._insert(db, keep + renumber)
        return len(rows)

    def clear(self) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM candidates")
