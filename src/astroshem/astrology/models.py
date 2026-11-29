from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True, slots=True)
class Location:
    name: str
    latitude: float
    longitude: float
    time_zone: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Enter a location name.")
        if not -90 <= self.latitude <= 90 or not -180 <= self.longitude <= 180:
            raise ValueError("Enter a latitude from −90 to 90 and a longitude from −180 to 180.")
        try:
            ZoneInfo(self.time_zone)
        except (ValueError, ZoneInfoNotFoundError) as error:
            raise ValueError("Enter an IANA time zone such as Europe/Berlin.") from error


BERLIN = Location("Berlin, Germany", 52.5200, 13.4050, "Europe/Berlin")


def utc_instants_for_local_time(local_time: datetime, time_zone: ZoneInfo) -> tuple[datetime, ...]:
    instants: list[datetime] = []
    for fold in (0, 1):
        instant = local_time.replace(tzinfo=time_zone, fold=fold).astimezone(UTC)
        # A skipped wall time round-trips to a different local time.
        if instant.astimezone(time_zone).replace(tzinfo=None) == local_time and instant not in instants:
            instants.append(instant)
    return tuple(instants)


@dataclass(frozen=True, slots=True)
class ChartRequest:
    instant_utc: datetime
    location: Location

    def __post_init__(self) -> None:
        if self.instant_utc.utcoffset() != timedelta(0):
            raise ValueError("A chart request requires a timezone-aware UTC datetime.")

    @property
    def local_time(self) -> datetime:
        return self.instant_utc.astimezone(ZoneInfo(self.location.time_zone))


@dataclass(frozen=True, slots=True)
class ChartPosition:
    label: str
    sign: str
    sign_degree: float
    longitude: float
    retrograde: bool | None = None
    point_id: str = ""


@dataclass(frozen=True, slots=True)
class ChartSnapshot:
    request: ChartRequest
    positions: tuple[ChartPosition, ...]
    cusps: tuple[ChartPosition, ...]
    lunar_phase: str
    elements: tuple[tuple[str, float], ...]
    modalities: tuple[tuple[str, float], ...]
    zodiac: str
    house_system: str
    requested_house_system: str
    perspective: str
    wheel_svg: bytes
    aspect_grid_svg: bytes

    @property
    def seventh_cusp(self) -> float:
        return self.cusps[6].longitude


@dataclass(frozen=True, slots=True)
class TransitAspect:
    transit_point: str
    aspect: str
    natal_point: str
    orb: float


@dataclass(frozen=True, slots=True)
class TransitSnapshot:
    natal: ChartRequest
    transit: ChartRequest
    wheel_svg: bytes
    aspects: tuple[TransitAspect, ...]
