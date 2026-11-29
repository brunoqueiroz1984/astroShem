from kerykeion import AstrologicalSubjectFactory, ChartDataFactory, ChartDrawer
from kerykeion.schemas import AstrologicalSubjectModel, KerykeionPointModel

from ..zodiac import SIGN_NAMES
from .models import ChartPosition, ChartRequest, ChartSnapshot, TransitAspect, TransitSnapshot


POINT_LABELS = {
    "Sun": "Sun",
    "Moon": "Moon",
    "Mercury": "Mercury",
    "Venus": "Venus",
    "Mars": "Mars",
    "Jupiter": "Jupiter",
    "Saturn": "Saturn",
    "Uranus": "Uranus",
    "Neptune": "Neptune",
    "Pluto": "Pluto",
    "True_North_Lunar_Node": "True North Node",
    "Ascendant": "Ascendant",
    "Medium_Coeli": "Midheaven",
}


def _position(point: KerykeionPointModel, label: str) -> ChartPosition:
    return ChartPosition(
        label, SIGN_NAMES[point.sign_num], point.position, point.abs_pos,
        retrograde=point.retrograde, point_id=point.name,
    )


def _subject(request: ChartRequest, name: str) -> AstrologicalSubjectModel:
    location = request.location
    return AstrologicalSubjectFactory.from_iso_utc_time(
        name=name,
        iso_utc_time=request.instant_utc.isoformat(),
        lng=location.longitude,
        lat=location.latitude,
        tz_str=location.time_zone,
        online=False,
        zodiac_type="Tropical",
        houses_system_identifier="P",
        perspective_type="Apparent Geocentric",
        active_points=list(POINT_LABELS),
    )


def calculate_chart(request: ChartRequest) -> ChartSnapshot:
    subject = _subject(request, "Sky chart")
    data = ChartDataFactory.create_natal_chart_data(subject, active_points=list(POINT_LABELS))
    drawer = ChartDrawer(
        data,
        theme="dark",
        style="modern",
        transparent_background=True,
        show_zodiac_background_ring=True,
    )

    elements = data.element_distribution
    modalities = data.quality_distribution
    return ChartSnapshot(
        request=request,
        positions=tuple(
            _position(getattr(subject, name.lower()), label) for name, label in POINT_LABELS.items()
        ),
        cusps=tuple(
            _position(getattr(subject, house.lower()), str(number))
            for number, house in enumerate(subject.houses_names_list, start=1)
        ),
        lunar_phase=subject.lunar_phase.moon_phase_name if subject.lunar_phase else "Unavailable",
        elements=(
            ("Fire", elements.fire_percentage),
            ("Earth", elements.earth_percentage),
            ("Air", elements.air_percentage),
            ("Water", elements.water_percentage),
        ),
        modalities=(
            ("Cardinal", modalities.cardinal_percentage),
            ("Fixed", modalities.fixed_percentage),
            ("Mutable", modalities.mutable_percentage),
        ),
        zodiac=subject.zodiac_type,
        house_system=subject.effective_houses_system_name,
        requested_house_system=subject.houses_system_name,
        perspective=subject.perspective_type,
        wheel_svg=drawer.generate_wheel_only_svg_string(remove_css_variables=True).encode("utf-8"),
        aspect_grid_svg=drawer.generate_aspect_grid_only_svg_string(
            remove_css_variables=True
        ).encode("utf-8"),
    )


def calculate_transit(natal: ChartRequest, transit: ChartRequest) -> TransitSnapshot:
    data = ChartDataFactory.create_transit_chart_data(
        _subject(natal, "Natal"), _subject(transit, "Transit"), active_points=list(POINT_LABELS),
    )
    drawer = ChartDrawer(
        data,
        theme="dark",
        style="modern",
        transparent_background=True,
        show_zodiac_background_ring=True,
    )
    aspects = (
        TransitAspect(
            POINT_LABELS[aspect.p2_name], aspect.aspect.title(), POINT_LABELS[aspect.p1_name], abs(aspect.orbit),
        )
        for aspect in data.aspects
    )
    return TransitSnapshot(
        natal, transit,
        drawer.generate_wheel_only_svg_string(remove_css_variables=True).encode("utf-8"),
        tuple(sorted(aspects, key=lambda aspect: (aspect.orb, aspect.transit_point, aspect.natal_point, aspect.aspect))),
    )
