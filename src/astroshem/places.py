import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from unicodedata import category, normalize


PLACES_DATABASE = Path(__file__).with_name("data") / "places.sqlite3"


@dataclass(frozen=True, slots=True)
class Place:
    label: str
    latitude: float
    longitude: float
    time_zone: str


def place_search_key(text: str) -> str:
    decomposed = normalize("NFKD", text.casefold())
    unaccented = "".join(character for character in decomposed if category(character) != "Mn")
    return " ".join(unaccented.split())


class PlaceRepository:
    def __init__(self, path: Path = PLACES_DATABASE) -> None:
        self._uri = f"{path.resolve().as_uri()}?mode=ro"

    def search(self, text: str, limit: int = 15) -> tuple[Place, ...]:
        prefix = place_search_key(text)
        if len(prefix) < 2 or limit < 1:
            return ()

        # SQLite can use the name index for these bounds independently of locale.
        with closing(sqlite3.connect(self._uri, uri=True)) as connection:
            matches = connection.execute(
                """
                WITH matches AS (
                    SELECT place_id, MIN((search_name != ?) * 2 + (1 - primary_name)) AS relevance
                    FROM place_names
                    WHERE search_name >= ? AND search_name < ?
                    GROUP BY place_id
                )
                SELECT p.label, p.latitude, p.longitude, p.time_zone
                FROM matches JOIN places AS p ON p.id = matches.place_id
                ORDER BY matches.relevance, p.population DESC, p.label, p.id
                LIMIT ?
                """,
                (prefix, prefix, prefix + "\U0010ffff", limit),
            )
            return tuple(Place(*row) for row in matches)
