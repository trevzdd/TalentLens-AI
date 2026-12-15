import pandas as pd
import pytest

from talentlens.matching import Requirements, WEIGHTS, rank_candidates, score_candidate


def test_weights_add_up_to_100():
    assert sum(WEIGHTS.values()) == 100


def test_perfect_candidate_gets_100(vocab):
    req = Requirements(["Python", "SQL"], ["Tableau"], [("English", "B2")], 3)
    r = score_candidate("Python, SQL, Tableau", "English (C1)", 5, req, vocab)
    assert r["score"] == 100
    assert r["has_all_must"] and r["meets_experience"]


def test_nothing_required_gives_no_score(vocab):
    r = score_candidate("Python", "English", 5, Requirements(), vocab)
    assert r["score"] is None  # no free points when HR asked for nothing


def test_only_asked_parts_count(vocab):
    req = Requirements(must_skills=["Python", "SQL"])
    assert score_candidate("Python", "", 0, req, vocab)["score"] == 50
    assert score_candidate("python, ms sql", "", 0, Requirements(must_skills=["Python"]), vocab)["score"] == 100


def test_language_levels(vocab):
    req = Requirements(languages=[("English", "B2")])
    assert score_candidate("", "English (C1)", 0, req, vocab)["score"] == 100
    assert score_candidate("", "English", 0, req, vocab)["score"] == 50  # level unknown: half, check it
    assert score_candidate("", "English (B1)", 0, req, vocab)["score"] == 0
    assert score_candidate("", "", 0, req, vocab)["missing_languages"] == [("English", "B2")]


def test_experience(vocab):
    req = Requirements(must_skills=["Python"], min_experience=3)
    assert score_candidate("Python", "", 3, req, vocab)["score"] == 100
    low = score_candidate("Python", "", 1, req, vocab)
    assert low["score"] == pytest.approx(85.7, abs=0.1)  # 60 of 70 points
    assert not low["meets_experience"]


def test_ranking_order_and_explanations(vocab):
    df = pd.DataFrame(
        [
            {"id": "C1", "name": "A", "skills": "SQL", "languages": "", "experience": 1},
            {"id": "C2", "name": "B", "skills": "SQL, Python", "languages": "English (B2)", "experience": 4},
            {"id": "C3", "name": "C", "skills": "", "languages": "", "experience": None},
        ]
    )
    req = Requirements(["SQL", "Python"], [], [("English", "B2")], 2)
    ranked = rank_candidates(df, req, vocab)
    assert list(ranked["id"]) == ["C2", "C1", "C3"]
    assert ranked.iloc[0]["score"] == 100
    assert "Python" in ranked.iloc[1]["missing_skills"]
