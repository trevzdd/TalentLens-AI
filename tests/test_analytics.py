import pandas as pd

from talentlens import analytics

CANDIDATES = pd.DataFrame(
    [
        {"id": "C1", "source": "LinkedIn", "vacancy_id": "V1", "status": "Hired", "added": "2026-01-01 09:00:00"},
        {"id": "C2", "source": "LinkedIn", "vacancy_id": "V1", "status": "Rejected", "added": "2026-01-02 09:00:00"},
        {"id": "C3", "source": "Referral", "vacancy_id": "", "status": "Interview", "added": "2026-02-01 09:00:00"},
        {"id": "C4", "source": "", "vacancy_id": "", "status": "Applied", "added": "2026-02-03 09:00:00"},
    ]
)
HISTORY = pd.DataFrame(
    [
        ("C1", "Applied", "2026-01-01 09:00:00"), ("C1", "Screening", "2026-01-03 09:00:00"),
        ("C1", "Interview", "2026-01-11 09:00:00"), ("C1", "Hired", "2026-01-25 09:00:00"),  # Offer skipped
        ("C2", "Applied", "2026-01-02 09:00:00"), ("C2", "Screening", "2026-01-04 09:00:00"),
        ("C2", "Rejected", "2026-01-05 09:00:00"),
        ("C3", "Applied", "2026-02-01 09:00:00"), ("C3", "Interview", "2026-02-05 09:00:00"),
        ("C4", "Applied", "2026-02-03 09:00:00"),
    ],
    columns=["candidate_id", "status", "changed_at"],
)


def test_funnel_counts_skipped_stages_and_rejected():
    f = analytics.funnel(CANDIDATES, HISTORY).set_index("stage")
    assert f["reached"].tolist() == [4, 3, 2, 1, 1]
    assert f.loc["Hired", "from_start"] == 25.0


def test_time_to_hire_and_durations():
    assert analytics.time_to_hire(CANDIDATES, HISTORY).tolist() == [24.0]
    d = analytics.stage_durations(CANDIDATES, HISTORY).set_index("from")
    assert d.loc["Applied", "candidates"] == 2 and d.loc["Applied", "median_days"] == 2.0


def test_by_source():
    g = analytics.by_group(CANDIDATES, HISTORY, "source").set_index("group")
    assert g.loc["LinkedIn", "candidates"] == 2 and g.loc["LinkedIn", "hire_rate"] == 50.0
    assert "—" in g.index  # empty source is shown as a dash


def test_nobody_hired_yet_and_empty_base():
    early = CANDIDATES[CANDIDATES["id"].isin(["C3", "C4"])]
    assert analytics.time_to_hire(early, HISTORY).empty
    empty = CANDIDATES.iloc[0:0]
    assert analytics.funnel(empty, HISTORY.iloc[0:0])["reached"].sum() == 0


def test_period_and_months():
    from datetime import date
    assert len(analytics.filter_period(CANDIDATES, date(2026, 2, 1), date(2026, 2, 28))) == 2
    assert analytics.added_per_month(CANDIDATES).to_dict() == {"2026-01": 2, "2026-02": 2}
