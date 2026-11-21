import json
from dataclasses import dataclass, field
from importlib.resources import files
from typing import Any
from unicodedata import category, normalize

from ..zodiac import SIGN_NAMES


SECTOR_WIDTH = 5


@dataclass(frozen=True, slots=True)
class Angel:
    number: int
    name: str

    @property
    def start_longitude(self) -> int:
        return (self.number - 1) * SECTOR_WIDTH

    @property
    def degree_range(self) -> str:
        sign_index, start = divmod(self.start_longitude, 30)
        return f"{start}°–{start + SECTOR_WIDTH}° {SIGN_NAMES[sign_index]}"


@dataclass(frozen=True, slots=True)
class Catalog:
    source_title: str
    source_url: str
    angels: tuple[Angel, ...]
    details_by_number: dict[int, dict[str, Any]] = field(default_factory=dict, compare=False, repr=False)

    def at_longitude(self, longitude: float) -> Angel:
        return self.angels[int((longitude % 360) // SECTOR_WIDTH)]

    def search(self, query: str) -> tuple[Angel, ...]:
        query = query.strip().casefold()
        if query.isdecimal():
            return tuple(angel for angel in self.angels if query.lstrip("0") == str(angel.number))
        name_query = _search_text(query)
        return tuple(angel for angel in self.angels if name_query in _search_text(angel.name))


def _search_text(value: str) -> str:
    return "".join(letter for letter in normalize("NFD", value.casefold()) if category(letter) != "Mn")


def load_catalog() -> Catalog:
    data = json.loads(files(__package__).joinpath("lenain.json").read_text(encoding="utf-8"))
    angels = tuple(Angel(**record) for record in data["angels"])
    if tuple(angel.number for angel in angels) != tuple(range(1, 73)):
        raise ValueError("The Shem catalog must contain entries 1 through 72 in order.")
    details = {int(number): record for number, record in data.get("details_by_number", {}).items()}
    return Catalog(data["source_title"], data["source_url"], angels, details)
