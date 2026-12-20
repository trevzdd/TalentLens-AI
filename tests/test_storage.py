import sqlite3

import pytest

from talentlens.storage import InvalidBackup, Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "base.sqlite")


def add(store, **row):
    ids, dups = store.add_candidates([{"name": "Ann Lee", "status": "Applied", **row}])
    return ids, dups


def test_add_and_read(store):
    ids, dups = add(store, email="ann@example.com", skills="SQL", file_name="ann.pdf",
                    file_data=b"%PDF", cv_text="Ann Lee SQL")
    assert ids == ["C0001"] and dups == []
    c = store.candidate("C0001")
    assert c["name"] == "Ann Lee" and c["cv_text"] == "Ann Lee SQL" and c["has_file"]
    assert store.cv_file("C0001") == ("ann.pdf", b"%PDF")
    assert store.count() == 1
    assert list(store.history("C0001")["status"]) == ["Applied"]


def test_duplicates_by_email_phone_or_name_and_file(store):
    add(store, email="ann@example.com", phone="+1 415 555 0100", file_name="ann.pdf")
    assert add(store, name="A. Lee", email="ANN@example.com")[0] == []
    assert add(store, name="Other", phone="1 (415) 555-0100", email="x@y.z")[1] == [("Other", "C0001")]
    assert add(store, name="Ann Lee", file_name="ann.pdf")[0] == []
    assert add(store, name="Ann Lee", file_name="ann_2025.pdf", email="new@x.com")[0] == ["C0002"]


def test_duplicates_inside_one_upload(store):
    ids, dups = store.add_candidates([
        {"name": "Ann Lee", "email": "ANN@example.com "},
        {"name": "Ann L.", "email": "ann@example.com"},  # same email
        {"name": "Bob Ray", "phone": "+44 20 7946 0958"},
        {"name": "Bob R.", "phone": "+442079460958"},  # same phone, written differently
        {"name": "Cy Dee", "phone": "12345"},  # too short to compare phones
        {"name": "Cy Dee", "phone": "12345", "file_name": "other.pdf"},  # same name, other file
        {"name": "Cy Dee", "phone": "12345", "file_name": "other.pdf"},  # same name and file
    ])
    assert ids == ["C0001", "C0002", "C0003", "C0004"]
    assert dups == [("Ann L.", "C0001"), ("Bob R.", "C0002"), ("Cy Dee", "C0004")]


def test_older_file_is_brought_up_to_date(tmp_path):
    path = tmp_path / "old.sqlite"
    with sqlite3.connect(path) as db:  # a base without the newer columns and tables
        db.execute("CREATE TABLE candidates (id TEXT PRIMARY KEY, name TEXT, skills TEXT)")
        db.execute("INSERT INTO candidates VALUES ('C0007', 'Old Timer', 'SQL')")
    store = Store(path)
    assert store.candidate("C0007")["name"] == "Old Timer"
    assert store.add_candidates([{"name": "New One"}])[0] == ["C0008"]
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] >= 2


def test_status_changes_are_recorded(store):
    add(store)
    store.set_status(["C0001"], "Interview", vacancy_id="V001")
    store.update_candidate("C0001", {"status": "Offer", "comment": "good"})
    store.update_candidate("C0001", {"comment": "very good"})  # no status change, no history row
    assert list(store.history("C0001")["status"]) == ["Applied", "Interview", "Offer"]
    c = store.candidate("C0001")
    assert c["vacancy_id"] == "V001" and c["comment"] == "very good"


def test_vacancies(store):
    vid = store.save_vacancy({"title": "Analyst", "must_skills": "SQL", "min_experience": "2"})
    assert vid == "V001"
    store.save_vacancy({"id": vid, "title": "Data Analyst", "state": "closed"})
    v = store.vacancy(vid)
    assert v["title"] == "Data Analyst" and v["state"] == "closed"
    store.delete_vacancy(vid)
    assert store.vacancies().empty


def test_delete_candidates(store):
    add(store)
    store.delete_candidates(["C0001"])
    assert store.count() == 0 and store.history().empty


def test_custom_skills(store):
    store.save_custom_skills({"Forklift": ["погрузчик", " "], "  Welding  ": []})
    assert store.custom_skills() == {"Forklift": ["погрузчик"], "Welding": []}


def test_backup_and_restore(store, tmp_path):
    add(store, email="a@b.c")
    backup = store.backup_bytes()
    add(store, name="Bob", email="bob@b.c")
    assert store.count() == 2
    assert store.restore_bytes(backup) == 1
    with pytest.raises(InvalidBackup):
        store.restore_bytes(b"this is not a database")


def test_wiped_file_is_recreated(store):
    add(store)
    store.path.unlink()
    assert store.count() == 0
    assert add(store)[0] == ["C0001"]


def test_base_from_version_1(tmp_path):
    path = tmp_path / "old.sqlite"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE candidates (id TEXT PRIMARY KEY, name TEXT, status TEXT, file TEXT, added TEXT)")
    db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value INTEGER)")
    db.execute("INSERT INTO meta VALUES ('next_id', 3)")
    db.execute("INSERT INTO candidates VALUES ('C0002', 'Old', 'Interview', 'old.pdf', '2026-01-01 10:00:00')")
    db.commit()
    db.close()
    s = Store(path)
    assert s.candidate("C0002")["file_name"] == "old.pdf"
    assert s.add_candidates([{"name": "New"}])[0] == ["C0003"]  # numbers are never reused
