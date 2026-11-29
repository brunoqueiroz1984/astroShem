from datetime import UTC, datetime
import socket

from kerykeion import AstrologicalSubjectFactory
from PyQt6.QtCore import QByteArray
from PyQt6.QtSvg import QSvgRenderer
import pytest

from astroshem.astrology.kerykeion_adapter import calculate_chart, calculate_transit
from astroshem.astrology.models import BERLIN, ChartRequest, Location, TransitAspect
from astroshem.shem.catalog import load_catalog


def test_fixed_chart_against_kerykeion_without_network(monkeypatch):
    def reject_network(*args, **kwargs):
        pytest.fail("The offline chart tried to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", reject_network)
    monkeypatch.setattr(socket.socket, "connect_ex", reject_network)
    instant = datetime(2026, 11, 20, 10, 11, 12, tzinfo=UTC)
    chart = calculate_chart(ChartRequest(instant, BERLIN))
    reference = AstrologicalSubjectFactory.from_iso_utc_time(
        name="Berlin", iso_utc_time=instant.isoformat(),
        lat=BERLIN.latitude, lng=BERLIN.longitude, tz_str=BERLIN.time_zone,
        online=False, active_points=["Sun", "Moon", "True_North_Lunar_Node"],
    )

    assert len(chart.positions) == 13
    assert len(chart.cusps) == 12
    assert chart.positions[0].longitude == pytest.approx(reference.sun.abs_pos)
    assert chart.positions[10].retrograde == reference.true_north_lunar_node.retrograde
    assert chart.seventh_cusp == pytest.approx(reference.seventh_house.abs_pos)
    assert chart.lunar_phase == reference.lunar_phase.moon_phase_name
    assert sum(percent for _, percent in chart.elements) == pytest.approx(100)
    assert sum(percent for _, percent in chart.modalities) == pytest.approx(100)
    assert chart.wheel_svg and chart.aspect_grid_svg


def test_polar_chart_reports_effective_house_system():
    location = Location("Tromsø", 69.6492, 18.9553, "Europe/Oslo")
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 20, 10, tzinfo=UTC), location))
    assert chart.requested_house_system == "Placidus"
    assert chart.house_system == "Porphyry"
    assert len(chart.cusps) == 12


def test_fixed_transit_comparison_uses_predictive_aspects_offline(monkeypatch):
    def reject_network(*args, **kwargs):
        pytest.fail("The offline transit comparison tried to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", reject_network)
    monkeypatch.setattr(socket.socket, "connect_ex", reject_network)
    natal = ChartRequest(datetime(1990, 6, 15, 12, tzinfo=UTC), BERLIN)
    new_york = Location("New York", 40.713, -74.006, "America/New_York")
    transit = ChartRequest(datetime(2026, 11, 20, 10, tzinfo=UTC), new_york)

    result = calculate_transit(natal, transit)

    assert (result.natal, result.transit) == (natal, transit)
    assert len(result.aspects) == 22
    assert result.aspects[0] == TransitAspect("Saturn", "Square", "Uranus", pytest.approx(0.1438832932))
    orbs = [aspect.orb for aspect in result.aspects]
    assert orbs == sorted(orbs)
    assert all(0 <= orb <= 3 for orb in orbs)
    renderer = QSvgRenderer(QByteArray(result.wheel_svg))
    assert renderer.isValid() and not renderer.viewBoxF().isEmpty()


def test_berlin_repeated_hour_retains_the_actual_utc_offset():
    first = ChartRequest(datetime(2026, 10, 25, 0, 30, tzinfo=UTC), BERLIN).local_time
    second = ChartRequest(datetime(2026, 10, 25, 1, 30, tzinfo=UTC), BERLIN).local_time
    assert first.isoformat() == "2026-10-25T02:30:00+02:00"
    assert second.isoformat() == "2026-10-25T02:30:00+01:00"


def test_lenain_order_search_and_sector_boundaries():
    catalog = load_catalog()
    assert [angel.number for angel in catalog.angels] == list(range(1, 73))
    assert [angel.number for angel in catalog.search("Lauviah")] == [11, 17]
    assert [angel.name for angel in catalog.search("sitael")] == ["Sitaël"]
    assert [angel.name for angel in catalog.search("01")] == ["Vehuiah"]
    assert catalog.at_longitude(0).name == "Vehuiah"
    assert catalog.at_longitude(4.999).number == 1
    assert catalog.at_longitude(5).number == 2
    assert catalog.at_longitude(30).degree_range == "0°–5° Taurus"
    assert catalog.at_longitude(359.999).name == "Mumiah"
    assert catalog.at_longitude(360).number == 1
