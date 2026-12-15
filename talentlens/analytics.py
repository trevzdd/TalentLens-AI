"""Recruitment analytics computed from the real candidate base.

Everything comes from the saved candidates and their status history, so
the numbers are only as good as the statuses HR keeps up to date. A
candidate who skipped a stage (Applied straight to Interview) is counted as
having passed the stages before it.
"""
from __future__ import annotations

import pandas as pd

from talentlens.storage import PIPELINE


def _stage_index(status: str) -> int:
    return PIPELINE.index(status) if status in PIPELINE else -1


def progress(candidates: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """One row per candidate: furthest stage reached and the first date of each stage."""
    hist = history[history["candidate_id"].isin(candidates["id"])].copy()
    hist["changed_at"] = pd.to_datetime(hist["changed_at"], errors="coerce")
    first = (
        hist[hist["status"].isin(PIPELINE)]
        .groupby(["candidate_id", "status"])["changed_at"].min()
        .unstack()
        .reindex(columns=PIPELINE)
    )
    out = candidates[["id", "source", "vacancy_id", "status", "added"]].set_index("id")
    out = out.join(first)
    reached_from_history = hist.assign(i=hist["status"].map(_stage_index)).groupby("candidate_id")["i"].max()
    out["furthest"] = pd.concat(
        [reached_from_history.reindex(out.index), out["status"].map(_stage_index)], axis=1
    ).max(axis=1).fillna(0).astype(int)
    out["Applied"] = out["Applied"].fillna(pd.to_datetime(out["added"], errors="coerce"))
    for stage in PIPELINE:  # a stage nobody reached yet is an all-empty column: keep it a date column
        out[stage] = pd.to_datetime(out[stage], errors="coerce")
    return out


def funnel(candidates: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """How many candidates reached each stage, and the conversion between stages."""
    prog = progress(candidates, history)
    reached = [int((prog["furthest"] >= i).sum()) for i in range(len(PIPELINE))]
    rows = []
    for i, stage in enumerate(PIPELINE):
        prev = reached[i - 1] if i else None
        rows.append(
            {
                "stage": stage,
                "reached": reached[i],
                "from_previous": None if prev is None else (round(100 * reached[i] / prev, 1) if prev else 0.0),
                "from_start": round(100 * reached[i] / reached[0], 1) if reached[0] else 0.0,
            }
        )
    return pd.DataFrame(rows)


def stage_durations(candidates: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """Days between consecutive stages, for candidates with both dates recorded."""
    prog = progress(candidates, history)
    rows = []
    for a, b in zip(PIPELINE, PIPELINE[1:]):
        days = (prog[b] - prog[a]).dt.total_seconds().div(86400).dropna()
        days = days[days >= 0]
        rows.append(
            {
                "from": a,
                "to": b,
                "candidates": int(len(days)),
                "median_days": round(float(days.median()), 1) if len(days) else None,
                "mean_days": round(float(days.mean()), 1) if len(days) else None,
            }
        )
    return pd.DataFrame(rows)


def time_to_hire(candidates: pd.DataFrame, history: pd.DataFrame) -> pd.Series:
    """Days from being added to being hired, for hired candidates."""
    prog = progress(candidates, history)
    days = (prog["Hired"] - prog["Applied"]).dt.total_seconds().div(86400).dropna()
    return days[days >= 0].round(1)


def by_group(candidates: pd.DataFrame, history: pd.DataFrame, column: str) -> pd.DataFrame:
    """Results per source or per vacancy: candidates, interviews, offers, hires, hire rate."""
    prog = progress(candidates, history)
    hired_days = (prog["Hired"] - prog["Applied"]).dt.total_seconds().div(86400)
    rows = []
    for group, part in prog.groupby(prog[column].replace("", "—")):
        n = len(part)
        hired = int((part["furthest"] >= PIPELINE.index("Hired")).sum())
        days = hired_days.reindex(part.index).dropna()
        rows.append(
            {
                "group": group,
                "candidates": n,
                "interview": int((part["furthest"] >= PIPELINE.index("Interview")).sum()),
                "offer": int((part["furthest"] >= PIPELINE.index("Offer")).sum()),
                "hired": hired,
                "hire_rate": round(100 * hired / n, 1) if n else 0.0,
                "median_days_to_hire": round(float(days.median()), 1) if len(days) else None,
            }
        )
    df = pd.DataFrame(
        rows, columns=["group", "candidates", "interview", "offer", "hired", "hire_rate", "median_days_to_hire"]
    )
    return df.sort_values(["candidates", "group"], ascending=[False, True]).reset_index(drop=True)


def added_per_month(candidates: pd.DataFrame) -> pd.Series:
    """Number of candidates added in each month ('2026-03': 12)."""
    months = pd.to_datetime(candidates["added"], errors="coerce").dt.strftime("%Y-%m").dropna()
    return months.value_counts().sort_index()


def filter_period(candidates: pd.DataFrame, start=None, end=None) -> pd.DataFrame:
    """Candidates added between two dates (inclusive)."""
    added = pd.to_datetime(candidates["added"], errors="coerce").dt.date
    mask = pd.Series(True, index=candidates.index)
    if start:
        mask &= added >= start
    if end:
        mask &= added <= end
    return candidates[mask]
