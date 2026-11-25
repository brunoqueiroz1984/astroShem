import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from unicodedata import category, normalize
from uuid import uuid4

from .astrology.models import ChartRequest, Location


SCHEMA_VERSION = 2


def tag_key(value: str) -> str:
    return normalize("NFC", normalize("NFC", value.strip()).casefold())


def validate_tag(value: str) -> str:
    tag = value.strip()
    if sum(character.isalpha() for character in tag) < 3:
        raise ValueError("A tag needs at least three letters.")
    if not all(
        character.isalpha() or category(character).startswith("M")
        or character.isdecimal() or character in "-_"
        for character in tag
    ):
        raise ValueError("Use letters, digits, hyphens, or underscores in tags.")
    return tag


def _subject_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise ValueError("Enter a subject name.")
    return name


@dataclass(frozen=True, slots=True)
class Subject:
    id: str
    name: str
    birth: ChartRequest
    notes: str = ""
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _subject_name(self.name))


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
                connection.execute("PRAGMA foreign_keys = ON")
                self._initialize(connection)
                yield connection
        except (OSError, sqlite3.Error, ValueError) as error:
            raise SubjectStoreError(f"Could not access the subjects database at {self.path}. {error}") from error

    @staticmethod
    def _initialize(connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version in (0, 1):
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
            if version in (0, 1):
                connection.execute("""
                    CREATE TABLE tags (
                        tag_key TEXT PRIMARY KEY NOT NULL,
                        name TEXT NOT NULL
                    )
                    """)
                connection.execute("""
                    CREATE TABLE subject_tags (
                        subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
                        tag_key TEXT NOT NULL REFERENCES tags(tag_key),
                        PRIMARY KEY (subject_id, tag_key)
                    )
                    """)
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                version = SCHEMA_VERSION
            connection.commit()
        if version != SCHEMA_VERSION:
            raise SubjectStoreError(f"Unsupported subjects database version {version}.")

    @staticmethod
    def _subject(row: sqlite3.Row, tags: list[str]) -> Subject:
        location = Location(row["place"], row["latitude"], row["longitude"], row["time_zone"])
        birth = ChartRequest(datetime.fromisoformat(row["instant_utc"]), location)
        return Subject(row["id"], row["name"], birth, row["notes"], tuple(tags))

    @staticmethod
    def _birth_values(birth: ChartRequest) -> tuple[str, str, float, float, str]:
        location = birth.location
        return (
            birth.instant_utc.isoformat(), location.name,
            location.latitude, location.longitude, location.time_zone,
        )

    def list_subjects(self) -> tuple[Subject, ...]:
        with self._connection() as connection:
            return self._read_subjects(connection)

    def list_tags(self) -> tuple[str, ...]:
        with self._connection() as connection:
            return tuple(row["name"] for row in connection.execute("SELECT name FROM tags ORDER BY tag_key"))

    def get(self, subject_id: str) -> Subject:
        with self._connection() as connection:
            return self._get(connection, subject_id)

    def _get(self, connection: sqlite3.Connection, subject_id: str) -> Subject:
        subjects = self._read_subjects(connection, subject_id)
        if not subjects:
            raise SubjectStoreError("This subject is no longer in the library.")
        return subjects[0]

    def _read_subjects(
        self, connection: sqlite3.Connection, subject_id: str | None = None,
    ) -> tuple[Subject, ...]:
        where = "WHERE subjects.id = ?" if subject_id is not None else ""
        rows = connection.execute(f"""
            SELECT subjects.*, tags.name AS tag_name
            FROM subjects
            LEFT JOIN subject_tags ON subject_tags.subject_id = subjects.id
            LEFT JOIN tags ON tags.tag_key = subject_tags.tag_key
            {where}
            ORDER BY subjects.rowid, tags.tag_key
            """, (subject_id,) if subject_id is not None else ())
        records: dict[str, tuple[sqlite3.Row, list[str]]] = {}
        for row in rows:
            _, tags = records.setdefault(row["id"], (row, []))
            if row["tag_name"] is not None:
                tags.append(row["tag_name"])
        return tuple(self._subject(row, tags) for row, tags in records.values())

    @staticmethod
    def _write_tags(connection: sqlite3.Connection, subject_id: str, tags: tuple[str, ...]) -> None:
        connection.execute("DELETE FROM subject_tags WHERE subject_id = ?", (subject_id,))
        for value in tags:
            tag = validate_tag(value)
            key = tag_key(tag)
            connection.execute(
                "INSERT INTO tags (tag_key, name) VALUES (?, ?) ON CONFLICT (tag_key) DO NOTHING", (key, tag),
            )
            connection.execute(
                """INSERT INTO subject_tags (subject_id, tag_key) VALUES (?, ?)
                   ON CONFLICT (subject_id, tag_key) DO NOTHING""", (subject_id, key),
            )

    def create(self, name: str, birth: ChartRequest, *, notes: str = "", tags: tuple[str, ...] = ()) -> Subject:
        subject = Subject(uuid4().hex, name, birth, notes)
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO subjects (name, instant_utc, place, latitude, longitude, time_zone, notes, id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (subject.name, *self._birth_values(birth), notes, subject.id),
            )
            if tags:
                self._write_tags(connection, subject.id, tags)
            return self._get(connection, subject.id)

    def update(
        self, subject_id: str, name: str, birth: ChartRequest | None = None, *,
        notes: str | None = None, tags: tuple[str, ...] | None = None, expected_birth: ChartRequest | None = None,
    ) -> Subject:
        name = _subject_name(name)
        with self._connection() as connection:
            if birth is None:
                updated = connection.execute(
                    "UPDATE subjects SET name = ?, notes = COALESCE(?, notes) WHERE id = ?", (name, notes, subject_id),
                )
            else:
                updated = connection.execute(
                    """UPDATE subjects SET name = ?, instant_utc = ?, place = ?, latitude = ?,
                       longitude = ?, time_zone = ?, notes = COALESCE(?, notes) WHERE id = ?""",
                    (name, *self._birth_values(birth), notes, subject_id),
                )
            if updated.rowcount == 0:
                raise SubjectStoreError("This subject is no longer in the library.")
            if tags is not None:
                self._write_tags(connection, subject_id, tags)
            saved = self._get(connection, subject_id)
            if expected_birth is not None and saved.birth != expected_birth:
                raise SubjectStoreError("This subject’s birth details changed. Reopen it from Subjects before editing.")
            return saved

    def delete(self, subject_id: str) -> None:
        with self._connection() as connection:
            deleted = connection.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
            if deleted.rowcount == 0:
                raise SubjectStoreError("This subject is no longer in the library.")
