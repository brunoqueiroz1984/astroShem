"""Build the bundled city index from a local set of GeoNames extracts."""

import argparse
import csv
import hashlib
import io
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from zoneinfo import available_timezones

from astroshem.places import PLACES_DATABASE, place_search_key


def _tsv_rows(path: Path) -> Iterator[list[str]]:
    with path.open(encoding="utf-8", newline="") as source:
        yield from csv.reader(
            (line for line in source if not line.startswith("#")), delimiter="\t", quoting=csv.QUOTE_NONE,
        )


def _label(name: str, region: str, country: str) -> str:
    parts = [name]
    for part in (region, country):
        if part and not any(part.casefold() == existing.casefold() for existing in parts):
            parts.append(part)
    return ", ".join(parts)


def build(source: Path, output: Path) -> tuple[int, int]:
    countries = {row[0]: row[4] for row in _tsv_rows(source / "countryInfo.txt") if row}
    regions = {row[0]: row[1] for row in _tsv_rows(source / "admin1CodesASCII.txt") if row}
    zones = available_timezones()
    archive_path = source / "cities500.zip"
    with archive_path.open("rb") as archive_file:
        checksum = hashlib.file_digest(archive_file, "sha256").hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    included = skipped = 0

    with TemporaryDirectory(dir=output.parent) as scratch, ZipFile(archive_path) as archive:
        database = Path(scratch) / output.name
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.executescript("""
                CREATE TABLE places (
                    id INTEGER PRIMARY KEY,
                    label TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    time_zone TEXT NOT NULL,
                    population INTEGER NOT NULL
                );
                CREATE TABLE place_names (
                    search_name TEXT NOT NULL,
                    place_id INTEGER NOT NULL REFERENCES places(id),
                    primary_name INTEGER NOT NULL,
                    PRIMARY KEY (search_name, place_id)
                ) WITHOUT ROWID;
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
                """)
            with io.TextIOWrapper(archive.open("cities500.txt"), encoding="utf-8", newline="") as cities:
                for row in csv.reader(cities, delimiter="\t", quoting=csv.QUOTE_NONE):
                    name, ascii_name, aliases = row[1:4]
                    place_id = int(row[0])
                    latitude, longitude = float(row[4]), float(row[5])
                    country_code, region_code, population, zone = row[8], row[10], row[14], row[17]
                    if zone not in zones or not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                        skipped += 1
                        continue
                    region = regions.get(f"{country_code}.{region_code}", "")
                    country = countries.get(country_code, country_code)
                    connection.execute(
                        "INSERT INTO places VALUES (?, ?, ?, ?, ?, ?)",
                        (place_id, _label(name, region, country), latitude, longitude, zone, int(population)),
                    )
                    primary_keys = {place_search_key(name), place_search_key(ascii_name)}
                    keys = primary_keys | {place_search_key(alias) for alias in aliases.split(",")}
                    connection.executemany(
                        "INSERT INTO place_names VALUES (?, ?, ?)",
                        ((key, place_id, key in primary_keys) for key in sorted(keys) if len(key) >= 2),
                    )
                    included += 1
            connection.executemany("INSERT INTO metadata VALUES (?, ?)", (
                ("source", "GeoNames cities500 with GeoNames country and administrative area names"),
                ("source_url", "https://download.geonames.org/export/dump/"),
                ("license", "CC BY 4.0"),
                ("license_url", "https://creativecommons.org/licenses/by/4.0/"),
                ("archive_sha256", checksum),
                ("archive_member_date", "-".join(f"{value:02d}" for value in archive.getinfo("cities500.txt").date_time[:3])),
            ))
            connection.commit()
            connection.execute("VACUUM")
        if not included:
            raise ValueError("The GeoNames extract did not contain any usable cities.")
        database.replace(output)

    return included, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Folder containing cities500.zip, countryInfo.txt and admin1CodesASCII.txt")
    parser.add_argument("--output", type=Path, default=PLACES_DATABASE)
    arguments = parser.parse_args()
    included, skipped = build(arguments.source, arguments.output)
    print(f"Wrote {included:,} places to {arguments.output}. Skipped {skipped:,} rows with unusable coordinates or time zones.")


if __name__ == "__main__":
    main()
