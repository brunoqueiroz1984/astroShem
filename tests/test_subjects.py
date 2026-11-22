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
