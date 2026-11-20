# AstroShem

AstroShem shows an astrology chart for the current time or a date you choose, with a 72-sector Shem HaMephorash ring around the zodiac. The chart and catalog run locally after installation.

## Run on Windows

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the project root.

```powershell
uv sync --locked --python 3.12
uv run --locked python -m astroshem
```

The first chart uses the Berlin preset. **Change location** accepts a name, signed latitude and longitude, and an IANA time zone such as `America/New_York`. The app remembers the location after a successful calculation.

Use **Change date** to pick a date and time in the chart location’s time zone, then click **Apply**. Changing locations keeps a manually selected instant and displays it in the new local time. Click **Now** to return to the current moment.

Hover over the Shem ring to see a sector’s angel. Click a sector to open its entry, or open **Shem angels** to search by name or number. Catalog selection highlights the matching sector when the ring is visible.

## Development

Run `uv run --locked pytest` to check the chart adapter, settings, ring alignment, and desktop interactions. The [project plan](plan.md) describes the architecture and backlog.

## Sources and licenses

The catalog uses Lazare Lenain’s `La Science cabalistique` (1823). The bundled names and numbering use the Magick.ly reading edition, licensed under CC BY 4.0. AstroShem derives tropical degree ranges from the angel order and Lenain’s five-degree correspondence. [Reading edition](https://magick.ly/kabbalah/yhvh/72angels) · [Correspondence tables](https://magick.ly/books/la-science-cabalistique/chapitre-4) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The repository contains the [GPLv3 license](LICENSE). Kerykeion and its libephemeris backend use AGPLv3. PyQt6 is available under GPLv3 and a commercial license. [Kerykeion licensing](https://github.com/g-battaglia/kerykeion/blob/main/LICENSING.md) · [PyQt licensing](https://www.riverbankcomputing.com/software/pyqt/)
