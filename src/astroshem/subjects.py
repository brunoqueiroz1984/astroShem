import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from .astrology.models import ChartRequest, Location


SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class Subject:
    id: str
    name: str
    birth: ChartRequest
    notes: str = ""

    def __post_init__(self) -> None:
        name = self.name.strip()
        if not name:
            raise ValueError("Enter a subject name.")
        object.__setattr__(self, "name", name)


class SubjectStoreError(Exception):
    """The subjects database could not complete the requested operation."""


class SubjectRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as connection, connection:
                connection.row_factory = sqlite3.Row
                self._initialize(connection)
                yield connection
        except (OSError, sqlite3.Error, ValueError) as error:
            raise SubjectStoreError(f"Could not access the subjects database at {self.path}. {error}") from error

    @staticmethod
    def _initialize(connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                connection.execute("""
                    CREATE TABLE subjects (
                        id TEXT PRIMARY KEY NOT NULL,
                        name TEXT NOT NULL,
                        instant_utc TEXT NOT NULL,
                        place TEXT NOT NULL,
                        latitude REAL NOT NULL,
                        longitude REAL NOT NULL,
                        time_zone TEXT NOT NULL,
                        notes TEXT NOT NULL DEFAULT ''
                    )
                    """)
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                version = SCHEMA_VERSION
            connection.commit()
        if version != SCHEMA_VERSION:
            raise SubjectStoreError(f"Unsupported subjects database version {version}.")

    @staticmethod
    def _subject(row: sqlite3.Row) -> Subject:
        location = Location(row["place"], row["latitude"], row["longitude"], row["time_zone"])
        birth = ChartRequest(datetime.fromisoformat(row["instant_utc"]), location)
        return Subject(row["id"], row["name"], birth, row["notes"])

    @staticmethod
    def _values(subject: Subject) -> tuple[str, str, str, float, float, str]:
        birth = subject.birth
        location = birth.location
        return (
            subject.name, birth.instant_utc.isoformat(), location.name,
            location.latitude, location.longitude, location.time_zone,
        )

    def list_subjects(self) -> tuple[Subject, ...]:
        with self._connection() as connection:
            return tuple(self._subject(row) for row in connection.execute("SELECT * FROM subjects"))

    def get(self, subject_id: str) -> Subject:
        with self._connection() as connection:
            return self._get(connection, subject_id)

    def _get(self, connection: sqlite3.Connection, subject_id: str) -> Subject:
        record = connection.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()
        if record is None:
            raise SubjectStoreError("This subject is no longer in the library.")
        return self._subject(record)

    def create(self, name: str, birth: ChartRequest) -> Subject:
        subject = Subject(uuid4().hex, name, birth)
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO subjects (name, instant_utc, place, latitude, longitude, time_zone, id)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (*self._values(subject), subject.id),
            )
        return subject

    def update(self, subject_id: str, name: str, birth: ChartRequest) -> Subject:
        subject = Subject(subject_id, name, birth)
        with self._connection() as connection:
            connection.execute(
                """UPDATE subjects SET name = ?, instant_utc = ?, place = ?, latitude = ?,
                   longitude = ?, time_zone = ? WHERE id = ?""",
                (*self._values(subject), subject_id),
            )
            return self._get(connection, subject_id)

    def delete(self, subject_id: str) -> None:
        with self._connection() as connection:
            deleted = connection.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
            if deleted.rowcount == 0:
                raise SubjectStoreError("This subject is no longer in the library.")
