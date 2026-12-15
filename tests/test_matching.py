import pandas as pd
import pytest

from matching import rank_candidates, score_candidate


def test_all_requirements_met_scores_100():
    r = score_candidate("Python, SQL", "English", 3, ["Python", "SQL"], ["English"], 2)
    assert r["score"] == 100 and r["meets_must"]


def test_names_are_normalised_on_both_sides():
    r = score_candidate("MS Excel, python3", "английский", 1, ["Excel", "Python"], ["English"], 0)
    assert r["score"] == 100


def test_empty_requirement_gives_no_free_points():
    # Only one skill is asked for and the candidate lacks it: 0, not 30.
    r = score_candidate("SQL", "English", 10, ["Python"], [], 0)
    assert r["score"] == 0
    assert r["language_points"] == 0 and r["experience_points"] == 0


def test_nothing_required_gives_no_score():
    assert score_candidate("Python", "English", 5, [], [], 0)["score"] is None


def test_weights_are_rescaled_to_100():
    # must (60) + experience (10) are active: 60/70 and 10/70 of 100.
    r = score_candidate("Python", "", 1, ["Python"], [], 5)
    assert r["must_points"] == pytest.approx(85.7, abs=0.1)
    assert r["experience_points"] == 0
    assert r["score"] == pytest.approx(85.7, abs=0.1)


def test_nice_to_have_adds_points_but_is_not_required():
    with_nice = score_candidate("Python, Tableau", "", 0, ["Python"], [], 0, nice_skills=["Tableau"])
    without = score_candidate("Python", "", 0, ["Python"], [], 0, nice_skills=["Tableau"])
    assert with_nice["score"] == 100
    assert without["score"] == pytest.approx(85.7, abs=0.1) and without["meets_must"]


def test_ranking_order_and_columns():
    df = pd.DataFrame(
        {
            "ID": ["C1", "C2"],
            "Name": ["Low", "High"],
            "Experience": [1, 5],
            "Skills": ["Excel", "Python, SQL"],
            "Languages": ["English", "English"],
            "Status": ["Applied", "Applied"],
        }
    )
    ranked = rank_candidates(df, ["Python", "SQL"], ["English"], 2, "Analyst")
    assert list(ranked["Candidate"]) == ["High", "Low"]
    assert ranked.loc[0, "ID"] == "C2"
    assert ranked.loc[1, "Missing skills"] == "Python, SQL"
