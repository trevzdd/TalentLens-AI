import pandas as pd

from storage import CandidateBase


def people(*names):
    return pd.DataFrame(
        {
            "Name": list(names),
            "Experience": [3] * len(names),
            "Skills": ["Python"] * len(names),
            "Languages": ["English"] * len(names),
            "Status": [""] * len(names),
            "Source": ["CV upload"] * len(names),
        }
    )


def test_add_assigns_ids_and_skips_duplicates(tmp_path):
    base = CandidateBase(tmp_path / "b.sqlite")
    assert base.add(people("Ann", "Bob")) == (2, 0)
    assert base.add(people("Bob", "Cid")) == (1, 1)
    df = base.load()
    assert list(df["ID"]) == ["C0001", "C0002", "C0003"]
    assert set(df["Status"]) == {"Applied"}


def test_base_survives_reopening(tmp_path):
    CandidateBase(tmp_path / "b.sqlite").add(people("Ann"))
    assert len(CandidateBase(tmp_path / "b.sqlite")) == 1


def test_apply_edits_changes_deletes_and_adds(tmp_path):
    base = CandidateBase(tmp_path / "b.sqlite")
    base.add(people("Ann", "Bob"))
    before = base.load()
    after = before.copy()
    after.loc[0, "Skills"] = "Python, SQL"
    after = after.drop(index=1)
    after = pd.concat([after, people("Dan")], ignore_index=True)

    assert base.apply_edits(before, after) == {"changed": 1, "deleted": 1, "added": 1}
    df = base.load()
    assert list(df["Name"]) == ["Ann", "Dan"]
    assert df.loc[0, "Skills"] == "Python, SQL"
    assert df.loc[1, "ID"] == "C0003"  # deleted IDs are not reused


def test_edits_keep_candidates_added_by_someone_else(tmp_path):
    base = CandidateBase(tmp_path / "b.sqlite")
    base.add(people("Ann"))
    before = base.load()
    base.add(people("Eve"))  # another HR user, meanwhile
    after = before.copy()
    after.loc[0, "Status"] = "Interview"
    base.apply_edits(before, after)
    assert list(base.load()["Name"]) == ["Ann", "Eve"]


def test_set_status_and_backup_restore(tmp_path):
    base = CandidateBase(tmp_path / "b.sqlite")
    base.add(people("Ann", "Bob"))
    base.set_status(["C0002"], "Screening")
    backup = base.load()

    base.clear()
    assert len(base) == 0
    assert base.replace_all(backup.astype(str)) == 2
    restored = base.load()
    assert list(restored["ID"]) == ["C0001", "C0002"]
    assert restored.loc[1, "Status"] == "Screening"
    base.add(people("Cid"))
    assert base.load()["ID"].iloc[-1] == "C0003"


def test_file_wiped_while_running_starts_empty(tmp_path):
    base = CandidateBase(tmp_path / "b.sqlite")
    base.add(people("Ann"))
    (tmp_path / "b.sqlite").unlink()
    assert len(base) == 0
    assert base.add(people("Bob")) == (1, 0)
