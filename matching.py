"""Transparent rule-based candidate matching.

The score is a weighted overlap between what a job requires and what a
candidate has. There is no machine learning here: every point can be traced.

Only the parts the job actually asks for count. If a job lists no
languages, the language points are shared out among the other parts, so
an empty requirement never gives free points. Skill and language names are
normalised first ("MS Excel" and "Excel" are the same skill).
"""
from __future__ import annotations

import pandas as pd

from resume_parser import canonical_language, canonical_skill

WEIGHTS = {"must": 60, "nice": 10, "languages": 20, "experience": 10}


def split_items(value) -> list[str]:
    """Turn 'Python, SQL' into ['Python', 'SQL']. Empty/NaN gives []."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    return [item.strip() for item in str(value).split(",") if item.strip()]


def _normalise(items, canonical) -> list[str]:
    """Canonical names, without duplicates, in the original order."""
    out: list[str] = []
    for item in items:
        name = canonical(item)
        if name and name.lower() not in {o.lower() for o in out}:
            out.append(name)
    return out


def score_candidate(
    skills,
    languages,
    experience,
    required_skills: list[str],
    required_languages: list[str],
    min_experience: float,
    nice_skills: list[str] | None = None,
    weights: dict[str, int] | None = None,
) -> dict:
    """Return the total score (0-100, or None if nothing is required) and its parts."""
    w = weights or WEIGHTS
    have_skills = {s.lower() for s in _normalise(split_items(skills), canonical_skill)}
    have_langs = {s.lower() for s in _normalise(split_items(languages), canonical_language)}
    must = _normalise(required_skills, canonical_skill)
    nice = [s for s in _normalise(nice_skills or [], canonical_skill) if s.lower() not in {m.lower() for m in must}]
    langs = _normalise(required_languages, canonical_language)

    experience = 0.0 if pd.isna(pd.to_numeric(experience, errors="coerce")) else float(experience)
    min_experience = float(min_experience or 0)

    must_hits = [s for s in must if s.lower() in have_skills]
    nice_hits = [s for s in nice if s.lower() in have_skills]
    lang_hits = [s for s in langs if s.lower() in have_langs]
    meets_exp = experience >= min_experience

    parts = {
        "must": (len(must_hits) / len(must)) if must else None,
        "nice": (len(nice_hits) / len(nice)) if nice else None,
        "languages": (len(lang_hits) / len(langs)) if langs else None,
        "experience": float(meets_exp) if min_experience > 0 else None,
    }
    active = {k: v for k, v in parts.items() if v is not None}
    total_weight = sum(w[k] for k in active)
    points = {k: (100 * w[k] / total_weight * v if k in active else 0.0) for k, v in parts.items()}

    return {
        "score": round(sum(points.values()), 1) if active else None,
        "must_points": round(points["must"], 1),
        "nice_points": round(points["nice"], 1),
        "language_points": round(points["languages"], 1),
        "experience_points": round(points["experience"], 1),
        "skill_hits": must_hits,
        "skill_misses": [s for s in must if s not in must_hits],
        "nice_hits": nice_hits,
        "language_hits": lang_hits,
        "language_misses": [s for s in langs if s not in lang_hits],
        "meets_must": len(must_hits) == len(must),
        "meets_experience": meets_exp,
    }


def rank_candidates(
    df: pd.DataFrame,
    required_skills: list[str],
    required_languages: list[str],
    min_experience: float,
    job_title: str = "",
    nice_skills: list[str] | None = None,
) -> pd.DataFrame:
    """Score every row of df and return a table sorted by score (best first)."""
    rows = []
    for _, person in df.iterrows():
        r = score_candidate(
            person["Skills"],
            person["Languages"],
            person["Experience"],
            required_skills,
            required_languages,
            min_experience,
            nice_skills,
        )
        rows.append(
            {
                "ID": person.get("ID", ""),
                "Candidate": person["Name"],
                "Status": person.get("Status", ""),
                "Job": job_title,
                "Match score (%)": r["score"],
                "Has all must-have skills": r["meets_must"],
                "Must-have pts": r["must_points"],
                "Nice-to-have pts": r["nice_points"],
                "Languages pts": r["language_points"],
                "Experience pts": r["experience_points"],
                "Matched skills": ", ".join(r["skill_hits"]) or "None",
                "Missing skills": ", ".join(r["skill_misses"]) or "None",
                "Matched nice-to-have": ", ".join(r["nice_hits"]) or "None",
                "Matched languages": ", ".join(r["language_hits"]) or "None",
                "Missing languages": ", ".join(r["language_misses"]) or "None",
                "Experience (years)": person["Experience"],
                "Meets experience requirement": r["meets_experience"],
            }
        )
    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values(
            "Match score (%)", ascending=False, kind="stable", na_position="last"
        ).reset_index(drop=True)
    return result
