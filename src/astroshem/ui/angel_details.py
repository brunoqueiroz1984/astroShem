from datetime import date
from html import escape
from typing import Any


def _month_day(value: str) -> str:
    day = date.fromisoformat(f"2000-{value}")
    return f"{day:%b}\N{NO-BREAK SPACE}{day.day}"


def _lines(*fields: tuple[str, str]) -> str:
    return "<br>".join(f"<b>{escape(label)}</b> &nbsp; {escape(value)}" for label, value in fields)


def angel_details_html(details: dict[str, Any] | None) -> str:
    if details is None:
        return "Details are unavailable for this angel."

    hebrew = details["hebrew"]
    attribute = details["attribute"]
    choir = details["choir"]
    zodiac = details["zodiac"]
    sphere = details["sphere_degrees"]
    decade = details["decade"]
    governed = details["governed_days"]
    invocation = details["invocation"]
    psalm = details["psalm"]

    names = hebrew["name"]
    if hebrew["pointed"] and hebrew["pointed"] != names:
        names = f'{names} · {hebrew["pointed"]}'
    choir_name = f'{choir["number"]}. {choir["name"]["en"]} ({choir["name"]["fr"]})'
    correspondences = _lines(
        ("Divine name", details["god_name"]),
        ("Choir", choir_name),
        ("Decade", f'{decade["number"]} of 36 · {decade["planet"]}'),
        ("Zodiac", f'{zodiac["sign"].title()} · sector {zodiac["quinance"]} of 6'),
        (
            "Lenain’s degrees",
            f'{zodiac["first_degree"]}–{zodiac["last_degree"]} within sign · '
            f'{sphere["first"]}–{sphere["last"]} of sphere',
        ),
    )
    timing = _lines(
        ("Governed days", f'{_month_day(governed["from"])} – {_month_day(governed["to"])}'),
        ("Presiding days", ", ".join(_month_day(day) for day in details["presiding_days"])),
        ("Invocation", f'{invocation["from"]}–{invocation["to"]}'),
    )
    psalm_text = f'<p><b>Psalm {psalm["number"]}:{psalm["verse"]}</b>'
    if psalm["latin"]:
        psalm_text += f'<br><i>{escape(psalm["latin"])}</i>'
    psalm_text += "</p>"

    descriptions = "".join(
        f"<p><b>{label}</b><br>{escape(details[key])}</p>"
        for key, label in (
            ("invoked_for", "Invoked for"),
            ("influences", "Influences"),
            ("born_under", "Born under"),
            ("contrary_genius", "Contrary genius"),
        )
        if details[key]
    )
    pages = ", ".join(str(page) for page in details["printed_pages"])
    reading_source = hebrew["reading_source"]
    reading = {"corroborated": "Corroborated", "hand": "Read by hand"}.get(reading_source, reading_source)
    source = _lines(("Printed pages", pages), ("Hebrew reading", reading))
    return (
        f'<p align="left" style="margin: 0; font-size: 16pt; color: #f1d29e;">{escape(names)}</p>'
        f'<p align="left"><b>{escape(attribute["en"])}</b><br><i>{escape(attribute["fr"])}</i></p>'
        f'<p>{correspondences}</p>'
        f'<p>{timing}</p>{psalm_text}{descriptions}'
        f'<p style="color: #a8b5cf;">{source}</p>'
    )
