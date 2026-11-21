from datetime import UTC, datetime
from xml.etree import ElementTree

from astroshem.astrology.kerykeion_adapter import calculate_chart
from astroshem.astrology.models import BERLIN, ChartRequest
from astroshem.ui.wheel_svg import KERYKEION, SVG, WheelSvg


def _aspect_lines(svg: bytes) -> list[tuple[str, str, dict[str, str]]]:
    return [
        (group.get(KERYKEION + "from"), group.get(KERYKEION + "to"), line.attrib)
        for group in ElementTree.fromstring(svg).iter(SVG + "g")
        if group.get(KERYKEION + "node") == "Aspect"
        for line in group.iter(SVG + "line")
    ]


def test_wheel_svg_matches_all_glyphs_and_thickens_only_connected_lines():
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 21, 10, tzinfo=UTC), BERLIN))
    wheel = WheelSvg(chart.wheel_svg)
    assert set(wheel.glyph_centers()) == {position.point_id for position in chart.positions}
    assert len(wheel.glyph_centers()) == 13

    original = _aspect_lines(chart.wheel_svg)
    highlighted = _aspect_lines(wheel.with_emphasized_aspects("Sun"))
    assert len(original) == len(highlighted)
    assert any("Sun" in line[:2] for line in original)
    assert any("Sun" not in line[:2] for line in original)
    for before, after in zip(original, highlighted, strict=True):
        assert before[:2] == after[:2]
        expected = before[2].copy()
        if "Sun" in before[:2]:
            expected["stroke-width"] = str(float(expected["stroke-width"]) * 2.5)
        assert after[2] == expected
    assert _aspect_lines(wheel.with_emphasized_aspects("Sun")) == highlighted
    assert wheel.with_emphasized_aspects("UnknownPoint") is None
