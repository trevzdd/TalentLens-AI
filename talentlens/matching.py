"""Transparent, rule-based matching of candidates to a vacancy.

No machine learning: every point can be traced back to a rule.

* Must-have skills: up to 60 points, shared equally between the skills.
* Nice-to-have skills: up to 10 points.
* Languages: up to 20 points. A language at or above the required level
  counts fully; with no level stated in the CV it counts half (HR should
  check it); below the required level it does not count.
* Minimum experience met: 10 points.

Only the parts the vacancy actually asks for count, and their points are
scaled so the total is out of 100: if no language is required, nobody gets
language points for free.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from talentlens.vocab import Vocabulary, format_languages, level_rank

WEIGHTS = {"must": 60, "nice": 10, "languages": 20, "experience": 10}


@dataclass
class Requirements:
    must_skills: list[str] = field(default_factory=list)
    nice_skills: list[str] = field(default_factory=list)
    languages: list[tuple[str, str | None]] = field(default_factory=list)
    min_experience: float = 0.0

    def is_empty(self) -> bool:
        return not (self.must_skills or self.nice_skills or self.languages or self.min_experience > 0)

    @classmethod
    def from_vacancy(cls, vacancy: dict, vocab: Vocabulary) -> "Requirements":
        return cls(
            must_skills=vocab.parse_skills(vacancy.get("must_skills", "")),
            nice_skills=vocab.parse_skills(vacancy.get("nice_skills", "")),
            languages=vocab.parse_languages(vacancy.get("languages", "")),
            min_experience=float(vacancy.get("min_experience") or 0),
        )


def score_candidate(skills, languages, experience, req: Requirements, vocab: Vocabulary) -> dict:
    """Score one candidate. Returns the total (0-100, None if nothing is required) and its parts."""
    have_skills = {s.lower() for s in vocab.parse_skills(skills)}
    have_langs = dict(vocab.parse_languages(languages))
    must = vocab.parse_skills(req.must_skills)
    nice = [s for s in vocab.parse_skills(req.nice_skills) if s.lower() not in {m.lower() for m in must}]
    try:
        experience = float(experience)
    except (TypeError, ValueError):
        experience = 0.0
    if experience != experience:  # NaN
        experience = 0.0

    must_hits = [s for s in must if s.lower() in have_skills]
    nice_hits = [s for s in nice if s.lower() in have_skills]

    lang_credit = 0.0
    lang_ok, lang_check, lang_missing = [], [], []
    for name, level in req.languages:
        if name not in have_langs:
            lang_missing.append((name, level))
            continue
        has = have_langs[name]
        if level is None or (has is not None and level_rank(has) >= level_rank(level)):
            lang_credit += 1
            lang_ok.append((name, has))
        elif has is None:
            lang_credit += 0.5
            lang_check.append((name, level))
        else:
            lang_missing.append((name, level))

    meets_exp = experience >= req.min_experience
    parts = {
        "must": len(must_hits) / len(must) if must else None,
        "nice": len(nice_hits) / len(nice) if nice else None,
        "languages": lang_credit / len(req.languages) if req.languages else None,
        "experience": float(meets_exp) if req.min_experience > 0 else None,
    }
    active = {k: v for k, v in parts.items() if v is not None}
    total_weight = sum(WEIGHTS[k] for k in active)
    points = {k: (100 * WEIGHTS[k] / total_weight * v if k in active else 0.0) for k, v in parts.items()}

    return {
        "score": round(sum(points.values()), 1) if active else None,
        "must_points": round(points["must"], 1),
        "nice_points": round(points["nice"], 1),
        "language_points": round(points["languages"], 1),
        "experience_points": round(points["experience"], 1),
        "matched_skills": must_hits,
        "missing_skills": [s for s in must if s not in must_hits],
        "matched_nice": nice_hits,
        "matched_languages": lang_ok,
        "languages_to_check": lang_check,
        "missing_languages": lang_missing,
        "has_all_must": len(must_hits) == len(must),
        "meets_experience": meets_exp,
    }


RESULT_COLUMNS = [
    "id", "name", "position", "status", "score", "has_all_must", "must_points", "nice_points",
    "language_points", "experience_points", "matched_skills", "missing_skills", "matched_nice",
    "matched_languages", "languages_to_check", "missing_languages", "experience", "meets_experience",
    "email", "phone",
]


def rank_candidates(df: pd.DataFrame, req: Requirements, vocab: Vocabulary) -> pd.DataFrame:
    """Score every candidate (rows with id, name, skills, languages, experience...), best first."""
    rows = []
    for _, person in df.iterrows():
        r = score_candidate(person.get("skills", ""), person.get("languages", ""), person.get("experience", 0), req, vocab)
        rows.append(
            {
                "id": person.get("id", ""),
                "name": person.get("name", ""),
                "position": person.get("position", ""),
                "status": person.get("status", ""),
                "score": r["score"],
                "has_all_must": r["has_all_must"],
                "must_points": r["must_points"],
                "nice_points": r["nice_points"],
                "language_points": r["language_points"],
                "experience_points": r["experience_points"],
                "matched_skills": ", ".join(r["matched_skills"]),
                "missing_skills": ", ".join(r["missing_skills"]),
                "matched_nice": ", ".join(r["matched_nice"]),
                "matched_languages": format_languages(r["matched_languages"]),
                "languages_to_check": format_languages(r["languages_to_check"]),
                "missing_languages": format_languages(r["missing_languages"]),
                "experience": person.get("experience", 0),
                "meets_experience": r["meets_experience"],
                "email": person.get("email", ""),
                "phone": person.get("phone", ""),
            }
        )
    result = pd.DataFrame(rows, columns=RESULT_COLUMNS)
    if not result.empty:
        result = result.sort_values("score", ascending=False, kind="stable", na_position="last").reset_index(drop=True)
    return result
