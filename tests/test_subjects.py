import sqlite3
from datetime import UTC, datetime

import pytest

from astroshem.astrology.models import BERLIN, ChartRequest, Location
from astroshem.subjects import SubjectRepository, SubjectStoreError


def test_subject_repository_round_trips_birth_data_and_keeps_stable_ids(tmp_path):
    path = tmp_path / "local" / "subjects.sqlite3"
    repository = SubjectRepository(path)
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    assert not path.exists()
    assert repository.list_subjects() == ()
    first = repository.create("  D’Arcy  ", birth)
    second = repository.create("D’Arcy", birth)
    assert first.id != second.id
    assert first.name == second.name == "D’Arcy"
    assert first.birth.local_time.fold == 1
    assert first.notes == ""

    reopened = SubjectRepository(path)
    assert reopened.get(first.id) == first
    tokyo = Location("Tokyo", 35.6762, 139.6503, "Asia/Tokyo")
    updated_birth = ChartRequest(datetime(1990, 2, 3, 5, 6, 7, tzinfo=UTC), tokyo)
    updated = reopened.update(first.id, "Edited D’Arcy", updated_birth)
    assert updated.id == first.id
    assert reopened.get(first.id).birth == updated_birth
    assert reopened.get(second.id) == second
    with pytest.raises(SubjectStoreError, match="no longer"):
        reopened.update("missing", "New", birth)
    assert len(reopened.list_subjects()) == 2


def test_delete_subject_commits_by_id_and_reports_missing_records(tmp_path):
    path = tmp_path / "subjects.sqlite3"
    repository = SubjectRepository(path)
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    first = repository.create("Ada", birth)
    second = repository.create("Ada", birth)

    repository.delete(first.id)
    reopened = SubjectRepository(path)
    assert reopened.list_subjects() == (second,)
    with pytest.raises(SubjectStoreError, match="no longer"):
        reopened.delete(first.id)
    assert reopened.list_subjects() == (second,)


def test_newer_schema_is_reported_without_modifying_it(tmp_path):
    path = tmp_path / "subjects.sqlite3"
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA user_version = 42")
        with pytest.raises(SubjectStoreError, match="Unsupported subjects database version 42"):
            SubjectRepository(path).list_subjects()
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 42
    finally:
        connection.close()


def _version_one_database(path, *, conflicting_table=False):
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    notes = "First line\n\n  Indented second line"
    with sqlite3.connect(path) as connection:
        connection.execute("""
            CREATE TABLE subjects (
                id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, instant_utc TEXT NOT NULL,
                place TEXT NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL,
                time_zone TEXT NOT NULL, notes TEXT NOT NULL DEFAULT ''
            )
            """)
        connection.execute("INSERT INTO subjects VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
            "legacy", "Ada", birth.instant_utc.isoformat(), BERLIN.name, BERLIN.latitude,
            BERLIN.longitude, BERLIN.time_zone, notes,
        ))
        if conflicting_table:
            connection.execute("CREATE TABLE subject_tags (unexpected TEXT)")
        connection.execute("PRAGMA user_version = 1")
    return birth, notes


def test_migrate_subject_database_preserves_notes_and_birth_data(tmp_path):
    path = tmp_path / "subjects.sqlite3"
    birth, notes = _version_one_database(path)
    repository = SubjectRepository(path)
    subject, = repository.list_subjects()
    assert (subject.id, subject.name, subject.birth, subject.notes, subject.tags) == ("legacy", "Ada", birth, notes, ())
    assert repository.list_tags() == ()

    saved = repository.update("legacy", "Ada", tags=("Family",))
    assert SubjectRepository(path).get("legacy") == saved
    assert saved.tags == ("Family",) and saved.notes == notes and saved.birth == birth
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (2,)


def test_failed_subject_migration_rolls_back_schema_changes(tmp_path):
    path = tmp_path / "subjects.sqlite3"
    _, notes = _version_one_database(path, conflicting_table=True)
    with pytest.raises(SubjectStoreError, match="already exists"):
        SubjectRepository(path).list_subjects()
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
        assert connection.execute("SELECT notes FROM subjects").fetchone() == (notes,)
        assert connection.execute("SELECT name FROM sqlite_master WHERE name = 'tags'").fetchone() is None


def test_reuse_tags_and_keep_catalog_when_associations_are_removed(tmp_path):
    path = tmp_path / "subjects.sqlite3"
    repository = SubjectRepository(path)
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    first = repository.create("Ada", birth, notes="First\nSecond", tags=(" Époque ", "époque", "Family-2024"))
    other = repository.create("Grace", birth, tags=("e\u0301POQUE", "family-2024"))
    assert first.tags == other.tags == ("Family-2024", "Époque")
    reopened = SubjectRepository(path)
    assert reopened.list_subjects() == (first, other)
    assert reopened.update(first.id, first.name, birth) == first

    assert reopened.update(first.id, first.name, notes="", tags=()).tags == ()
    assert reopened.get(first.id).notes == ""
    reopened.delete(other.id)
    assert reopened.list_tags() == ("Family-2024", "Époque")
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM subject_tags").fetchone() == (0,)


def test_failed_subject_save_rolls_back_birth_notes_and_tags(tmp_path):
    path = tmp_path / "subjects.sqlite3"
    repository = SubjectRepository(path)
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    subject = repository.create("Ada", birth, notes="Original", tags=("Family",))
    with sqlite3.connect(path) as connection:
        connection.execute("""
            CREATE TRIGGER fail_tag_write BEFORE INSERT ON subject_tags WHEN NEW.tag_key = 'blocked'
            BEGIN SELECT RAISE(ABORT, 'Tag write failed'); END
            """)
    changed_birth = ChartRequest(birth.instant_utc.replace(day=28), BERLIN)
    with pytest.raises(SubjectStoreError, match="Tag write failed"):
        repository.update(subject.id, "Edited", changed_birth, notes="Changed", tags=("New", "Blocked"))
    with pytest.raises(SubjectStoreError, match="Tag write failed"):
        repository.create("Grace", birth, notes="New note", tags=("Blocked",))
    with pytest.raises(SubjectStoreError, match="at least three letters"):
        repository.update(subject.id, "Edited", tags=("ab-2024",))
    assert repository.list_subjects() == (subject,)
    assert repository.list_tags() == ("Family",)


def test_metadata_save_detects_birth_changes_from_another_connection(tmp_path):
    path = tmp_path / "subjects.sqlite3"
    repository = SubjectRepository(path)
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    subject = repository.create("Ada", birth, notes="Original", tags=("Family",))
    changed_birth = ChartRequest(birth.instant_utc.replace(day=28), BERLIN)
    changed = SubjectRepository(path).update(subject.id, "Ada", changed_birth)

    with pytest.raises(SubjectStoreError, match="birth details changed"):
        repository.update(subject.id, "Edited", notes="New", tags=("Draft",), expected_birth=birth)
    assert repository.get(subject.id) == changed
    assert repository.list_tags() == ("Family",)
