# AstroShem

AstroShem shows an astrology chart for the current time or a date you choose, with a 72-sector Shem HaMephorash ring around the zodiac. The chart and catalog run locally after installation.

## Run on Windows

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the project root.

```powershell
uv sync --locked --python 3.12
uv run --locked python -m astroshem
```

The first chart uses the Berlin preset. **Change location** accepts a name, signed latitude and longitude, and an IANA time zone such as `America/New_York`. The app remembers the location after a successful calculation.

In **Change location**, **Save chart**, and **Edit chart**, type at least two characters into **Search city**. Select a match to fill in the place name, coordinates, and time zone. You can edit those fields afterward or enter a location manually. City search works offline.

Use **Change date** to pick a date and time in the chart location’s time zone, then click **Apply**. Changing locations keeps a manually selected instant and displays it in the new local time. Click **Now** to return to the current moment.

Hover over the Shem ring to see a sector’s angel. Click a sector to open its entry, or open **Shem angels** to search by name or number. Catalog selection highlights the matching sector when the ring is visible.

Check **Decan ring** to show the 36 Chaldean faces and their planetary rulers. Hover over a decan for its ruler and degree range. Click a decan to select it, or select a chart glyph or Shem angel to highlight its corresponding decan.

Hover over a chart glyph to see its zodiac position. Click it to highlight the point and its aspects and open the associated angel. Press **Esc** to clear the point highlight.

## Saved natal charts

On Home, click **Save chart** to enter a subject’s name and review their birth details. Open **Subjects** from the left sidebar to search your library and view a chart. Use the button at the top of the sidebar to collapse or expand it. **Edit chart** updates the open subject, and **Now** returns to the current sky.

AstroShem stores the library locally in `subjects.sqlite3` in its per-user application data folder under `%LOCALAPPDATA%` on Windows. The saved birth details are used to calculate the chart when you open it.

## Build and download executables

Run this command from the project root on the operating system you are building for. The shared PyInstaller recipe writes the bundle to `dist/`.

```text
uv run --locked --python 3.12 --group build python -m PyInstaller --noconfirm AstroShem.spec
```

| GitHub Actions download | How to launch after extracting |
| --- | --- |
| `AstroShem-windows-x64.zip` | Open `AstroShem/AstroShem.exe`. |
| `AstroShem-linux-x64.tar.gz` | On Ubuntu 24.04 or newer, run `./AstroShem/AstroShem`. |
| `AstroShem-macos-arm64.tar.gz` | On an Apple Silicon Mac, open `AstroShem.app`. The CI bundle is ad hoc signed for testing and macOS may require approval in **System Settings → Privacy & Security**. |

Keep each extracted bundle intact. Use `tar -xzf <archive>` for the Linux and macOS artifacts to preserve executable permissions and symlinks. Linux requires the Qt X11 runtime libraries listed in the workflow, including `libxcb-cursor0`. [Qt Linux requirements](https://doc.qt.io/qt-6/linux-requirements.html) · [Opening test builds on macOS](https://support.apple.com/en-us/102445)

## Development

Run `uv run --locked pytest` to check the chart adapter, settings, ring alignment, and desktop interactions. The [project plan](plan.md) describes the architecture and backlog.

To rebuild the bundled city index, download `cities500.zip`, `admin1CodesASCII.txt`, and `countryInfo.txt` into one folder and run `uv run --locked python scripts/build_places.py <folder>`. [GeoNames downloads](https://download.geonames.org/export/dump/)

## Sources and licenses

The offline city index adapts city records, alternate names, country labels, and regional labels from GeoNames under CC BY 4.0. AstroShem joins those records, normalizes names for search, and packages them in SQLite. [GeoNames dataset and license](https://download.geonames.org/export/dump/readme.txt) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The catalog uses Lazare Lenain’s `La Science cabalistique` (1823). The bundled names and numbering use the Magick.ly reading edition, licensed under CC BY 4.0. AstroShem derives tropical degree ranges from the angel order and Lenain’s five-degree correspondence. [Reading edition](https://magick.ly/kabbalah/yhvh/72angels) · [Correspondence tables](https://magick.ly/books/la-science-cabalistique/chapitre-4) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The repository contains the [GPLv3 license](LICENSE). Kerykeion and its libephemeris backend use AGPLv3. PyQt6 is available under GPLv3 and a commercial license. [Kerykeion licensing](https://github.com/g-battaglia/kerykeion/blob/main/LICENSING.md) · [PyQt licensing](https://www.riverbankcomputing.com/software/pyqt/)
