from PyQt6.QtCore import QSettings

from .astrology.models import BERLIN, Location


def load_location(settings: QSettings) -> Location:
    try:
        stored = settings.value("chart/location")
        return Location(**stored) if isinstance(stored, dict) else BERLIN
    except (TypeError, ValueError):
        return BERLIN


def save_location(settings: QSettings, location: Location) -> None:
    settings.setValue(
        "chart/location",
        {
            "name": location.name,
            "latitude": location.latitude,
            "longitude": location.longitude,
            "time_zone": location.time_zone,
        },
    )
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        raise OSError("AstroShem could not save this location for the next launch.")
