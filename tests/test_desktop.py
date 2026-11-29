from dataclasses import replace
from datetime import UTC, datetime
from math import atan2, cos, degrees, dist, radians, sin
import os
import re
from threading import Event
from time import monotonic
from xml.etree import ElementTree

from PyQt6.QtCore import QDate, QPoint, QPointF, QSettings, Qt, QTime, QTimer
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QDoubleSpinBox, QHeaderView, QLabel, QLineEdit, QMessageBox,
    QPlainTextEdit, QPushButton, QTableWidget, QTabWidget, QTimeEdit, QToolButton, QTreeWidget, QWidget,
)
import pytest

from astroshem import app, transit_controller
from astroshem.astrology.decans import face_at_longitude
from astroshem.astrology.kerykeion_adapter import calculate_chart, calculate_transit
from astroshem.astrology.models import BERLIN, ChartRequest, Location, TransitAspect, TransitSnapshot
from astroshem.settings import load_location, save_location
from astroshem.shem.catalog import load_catalog
from astroshem.subjects import SubjectRepository, SubjectStoreError
from astroshem.ui.chart_view import ChartView
from astroshem.ui.date_time_dialog import DateTimeDialog
from astroshem.ui.location_dialog import LocationDialog
from astroshem.ui.main_window import MainWindow
from astroshem.ui.style import DARK_STYLE
from astroshem.ui.subject_dialog import SubjectDialog
from astroshem.ui.wheel_svg import KERYKEION, SVG, WheelSvg
from astroshem.zodiac import format_sign_degree


@pytest.fixture(scope="session")
def application():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    application = QApplication([])
    application.setStyle("Fusion")
    application.setStyleSheet(DARK_STYLE)
    return application


def _aries_angle_in_svg(wheel_svg: bytes) -> float:
    wheel = ElementTree.fromstring(wheel_svg)
    svg_namespace = "http://www.w3.org/2000/svg"
    metadata_namespace = "https://www.kerykeion.net/"
    modern_wheel = next(
        group for group in wheel.iter(f"{{{svg_namespace}}}g")
        if group.get(f"{{{metadata_namespace}}}node") == "ModernHoroscope"
    )
    assert modern_wheel.get("transform") == "rotate(-90 50.0 50.0)"
    aries = next(
        group for group in modern_wheel.iter(f"{{{svg_namespace}}}g")
        if group.get(f"{{{metadata_namespace}}}signnumber") == "0"
    )
    wedge = aries.find(f"{{{svg_namespace}}}path")
    x, y = (float(value) for value in re.match(r"M\s+([\d.]+),([\d.]+)", wedge.attrib["d"]).groups())
    # Convert the actual wedge start into the screen angle after the SVG rotation.
    return degrees(atan2(x - 50, y - 50))


@pytest.mark.parametrize(("hour", "window_size"), [(10, (1280, 820)), (16, (1060, 710))])
def test_shem_selection_follows_svg_rotation_after_resize(application, hour, window_size):
    window = MainWindow(load_catalog())
    window.resize(*window_size)
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 20, hour, tzinfo=UTC), BERLIN))
    window.set_chart(chart)
    window.show()
    application.processEvents()

    wheel = window.findChild(ChartView)
    tabs = window.findChild(QTabWidget)
    angels = window.findChild(QTreeWidget)
    radius = min(wheel.width(), wheel.height()) * 55.5 / 122
    angle = radians(_aries_angle_in_svg(chart.wheel_svg) + 2.5)
    aries_sector = QPoint(
        round(wheel.width() / 2 + radius * cos(angle)),
        round(wheel.height() / 2 - radius * sin(angle)),
    )
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=aries_sector)
    assert tabs.tabText(tabs.currentIndex()) == "Shem angels"
    vehuiah = angels.currentItem()
    assert vehuiah.text(0).startswith("01   Vehuiah")
    assert vehuiah.isExpanded()
    details_card = angels.itemWidget(vehuiah.child(0), 0)
    details = details_card.text()
    assert "והויה" in details
    assert "Seraphim" in details
    assert "Psalm 3:3" in details
    assert "<b>Rules</b>" not in details

    application.processEvents()
    assert details_card.heightForWidth(details_card.width()) <= details_card.height()
    selected_ring = wheel.grab().toImage()
    selected_scale = selected_ring.devicePixelRatio()
    # Sample the sector fill outward from the number at its center.
    highlight_radius = min(wheel.width(), wheel.height()) * 58 / 122
    sample_x = wheel.width() / 2 + highlight_radius * cos(angle)
    sample_y = wheel.height() / 2 - highlight_radius * sin(angle)
    assert selected_ring.pixelColor(
        round(sample_x * selected_scale), round(sample_y * selected_scale)
    ).name() == "#c49d62"

    QTest.keyClick(angels, Qt.Key.Key_Down)
    jeliel = angels.currentItem()
    assert jeliel.text(0).startswith("02   Jeliel")
    assert jeliel.isExpanded()
    assert not vehuiah.isExpanded()
    assert "יליאל" in angels.itemWidget(jeliel.child(0), 0).text()
    assert wheel._selected == 2
    window.findChild(QCheckBox, "shemRingToggle").setChecked(False)
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=aries_sector)
    assert wheel._selected == 2
    window.close()


def test_decan_ring_toggles_and_highlights_linked_selections(application):
    window = MainWindow(load_catalog())
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 20, 16, tzinfo=UTC), BERLIN))
    window.set_chart(chart)
    window.show()
    application.processEvents()
    wheel = window.findChild(ChartView)
    angels = window.findChild(QTreeWidget)
    decans = window.findChild(QCheckBox, "decanRingToggle")
    shem = window.findChild(QCheckBox, "shemRingToggle")
    aries_angle = _aries_angle_in_svg(chart.wheel_svg)

    def at(longitude, radius, outer_radius):
        angle = radians(aries_angle + longitude)
        pixel_radius = radius * min(wheel.width(), wheel.height()) / (2 * (outer_radius + 2))
        return QPointF(
            wheel.width() / 2 + pixel_radius * cos(angle),
            wheel.height() / 2 - pixel_radius * sin(angle),
        ).toPoint()

    def fill_at(position):
        image = wheel.grab().toImage()
        return image.pixelColor(position * image.devicePixelRatio()).name()

    assert not decans.isChecked()
    QTest.mouseClick(decans, Qt.MouseButton.LeftButton)
    assert decans.isChecked() and shem.isChecked()

    # The second 5° Shem sector shares the first 10° Aries decan.
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=at(7.5, 63.5, 67))
    assert angels.currentItem().data(0, Qt.ItemDataRole.UserRole) == 2
    assert wheel._highlighted_face() is face_at_longitude(0)
    assert fill_at(at(2.5, 57, 67)) == "#c49d62"

    target = at(15, 55, 67)
    QTest.mouseMove(wheel, wheel.rect().center())
    QTest.mouseMove(wheel, target)
    assert wheel.toolTip() == "Sun · 10°–20° Aries"
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=target)
    assert angels.currentItem() is None and not angels.selectedItems()
    assert wheel._highlighted_face() is face_at_longitude(10)

    shem.setChecked(False)
    window.resize(1090, 740)
    application.processEvents()
    assert fill_at(at(12.5, 57, 58)) == "#c49d62"
    QTest.mouseClick(decans, Qt.MouseButton.LeftButton)
    assert not decans.isChecked() and not shem.isChecked()
    QTest.mouseClick(decans, Qt.MouseButton.LeftButton)
    assert fill_at(at(12.5, 57, 58)) == "#c49d62"

    sun = next(point for point in chart.positions if point.point_id == "Sun")
    sun_center = WheelSvg(chart.wheel_svg).glyph_centers()["Sun"]
    scale = min(wheel.width(), wheel.height()) / 120
    x, y = sun_center
    glyph = QPointF(wheel.width() / 2 + (x - 50) * scale, wheel.height() / 2 + (y - 50) * scale)
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=glyph.toPoint())
    assert angels.currentItem().isExpanded()
    assert wheel._highlighted_face() is face_at_longitude(sun.longitude)
    window.close()


def test_clicking_a_filtered_angel_expands_its_details(application):
    window = MainWindow(load_catalog())
    window.show()
    tabs = window.findChild(QTabWidget)
    tabs.setCurrentIndex(1)
    search = tabs.currentWidget().findChild(QLineEdit)
    search.setText("Lauviah")
    tree = tabs.currentWidget().findChild(QTreeWidget)
    application.processEvents()
    assert tree.topLevelItemCount() == 2
    angel = tree.topLevelItem(1)
    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=tree.visualItemRect(angel).center())

    assert tree.currentItem() is angel
    assert angel.isExpanded()
    assert "Gemini · sector 5 of 6" in tree.itemWidget(angel.child(0), 0).text()
    assert window.findChild(ChartView)._selected == 17
    window.close()


def _glyph_position(wheel, center, *, ring_visible=True):
    scale = min(wheel.width(), wheel.height()) / (122 if ring_visible else 104)
    x, y = center
    return QPointF(wheel.width() / 2 + (x - 50) * scale, wheel.height() / 2 + (y - 50) * scale)


@pytest.mark.parametrize(
    ("point_id", "ring_visible"),
    [("Sun", True), ("True_North_Lunar_Node", True), ("Ascendant", False), ("Medium_Coeli", False)],
)
def test_chart_point_hover_and_click_open_linked_angel(application, point_id, ring_visible):
    catalog = load_catalog()
    window = MainWindow(catalog)
    window.show()
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 21, 10, tzinfo=UTC), BERLIN))
    window.set_chart(chart)
    if not ring_visible:
        window.resize(1050, 710)
        window.findChild(QCheckBox, "shemRingToggle").setChecked(False)
    tabs = window.findChild(QTabWidget)
    tabs.widget(1).findChild(QLineEdit).setText("no matching angels")
    application.processEvents()

    wheel = window.findChild(ChartView)
    position = next(row for row in chart.positions if row.point_id == point_id)
    center = WheelSvg(chart.wheel_svg).glyph_centers()[point_id]
    target = _glyph_position(wheel, center, ring_visible=ring_visible).toPoint()
    QTest.mouseMove(wheel, wheel.rect().center())
    QTest.mouseMove(wheel, target)
    tooltip = f"{position.label} · {format_sign_degree(position.sign_degree)} {position.sign}"
    if point_id in ("Sun", "True_North_Lunar_Node"):
        assert position.retrograde is not None
        tooltip += " · Retrograde" if position.retrograde else " · Direct"
    assert wheel.toolTip() == tooltip
    assert wheel._hovered_point.position == position
    assert wheel._selected_point is None

    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=target)
    QTest.mouseMove(wheel, wheel.rect().center())
    assert wheel.toolTip() == ""
    assert wheel._hovered_point is None
    assert wheel._selected_point.position == position
    angel = catalog.at_longitude(position.longitude)
    assert tabs.tabText(tabs.currentIndex()) == "Shem angels"
    row = tabs.currentWidget().findChild(QTreeWidget).currentItem()
    assert row.data(0, Qt.ItemDataRole.UserRole) == angel.number
    assert row.isExpanded() and wheel._selected == angel.number
    assert window.findChild(QCheckBox, "shemRingToggle").isChecked() == ring_visible
    window.close()


@pytest.mark.parametrize(("longitude", "angel_number"), [(4.99999, 1), (5.0, 2)])
def test_point_click_uses_unrounded_longitude_even_without_aspects(application, longitude, angel_number):
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 21, 10, tzinfo=UTC), BERLIN))
    points = tuple(
        replace(point, longitude=longitude, sign_degree=longitude, sign="Aries")
        if point.point_id == "Sun" else point for point in chart.positions
    )
    root = ElementTree.fromstring(chart.wheel_svg)
    aspect_core = next(group for group in root.iter(SVG + "g") if group.get(KERYKEION + "node") == "AspectCore")
    for group in list(aspect_core):
        if "Sun" in (group.get(KERYKEION + "from"), group.get(KERYKEION + "to")):
            aspect_core.remove(group)
    chart = replace(chart, positions=points, wheel_svg=ElementTree.tostring(root))
    window = MainWindow(load_catalog())
    window.set_chart(chart)
    window.show()
    application.processEvents()
    wheel = window.findChild(ChartView)
    center = WheelSvg(chart.wheel_svg).glyph_centers()["Sun"]
    target = _glyph_position(wheel, center).toPoint()
    QTest.mouseMove(wheel, wheel.rect().center())
    QTest.mouseMove(wheel, target)
    assert "5°00′00″ Aries" in wheel.toolTip()
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=target)
    assert wheel._selected == angel_number
    assert wheel._selected_point.position.point_id == "Sun"
    assert wheel._emphasized_wheel is None
    window.close()


def test_crowded_glyphs_pick_nearest_and_clear_selection(application):
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 21, 10, tzinfo=UTC), BERLIN))
    window = MainWindow(load_catalog())
    window.set_chart(chart)
    window.show()
    application.processEvents()
    wheel = window.findChild(ChartView)
    centers = WheelSvg(chart.wheel_svg).glyph_centers()
    neptune = centers["Neptune"]
    saturn = centers["Saturn"]
    assert dist(neptune, saturn) < 4.9  # The 2.45-unit hit areas overlap.
    for fraction, expected in ((0.45, "Neptune"), (0.55, "Saturn")):
        x = neptune[0] + fraction * (saturn[0] - neptune[0])
        y = neptune[1] + fraction * (saturn[1] - neptune[1])
        point = wheel._point_at(_glyph_position(wheel, (x, y)))
        assert point.position.point_id == expected

    target = _glyph_position(wheel, centers["Sun"]).toPoint()
    angels = window.findChild(QTreeWidget)
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=target)
    renderer = wheel._emphasized_wheel
    assert renderer is not None
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=target)
    assert wheel._emphasized_wheel is renderer

    for clear_with in ("other angel", "escape", "empty wheel", "filter", "new chart"):
        QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=target)
        assert wheel._selected_point.position.point_id == "Sun"
        assert wheel._emphasized_wheel.isValid()
        if clear_with == "other angel":
            QTest.keyClick(angels, Qt.Key.Key_Down)
        elif clear_with == "escape":
            entry = angels.currentItem()
            QTest.keyClick(angels, Qt.Key.Key_Escape)
            assert angels.currentItem() is entry
        elif clear_with == "empty wheel":
            QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=wheel.rect().center())
        elif clear_with == "filter":
            angels.parentWidget().findChild(QLineEdit).setText("no matching angels")
        else:
            window.set_chart(chart)
        assert wheel._selected_point is None
        assert wheel._emphasized_wheel is None
    window.close()


def test_now_settings_and_failed_calculation(application, tmp_path, monkeypatch):
    settings_path = str(tmp_path / "settings.ini")
    settings = QSettings(settings_path, QSettings.Format.IniFormat)
    window = MainWindow(load_catalog())
    controller = app.ChartController(window, settings, SubjectRepository(tmp_path / "subjects.sqlite3"))
    first = datetime(2026, 11, 20, 10, 11, 12, tzinfo=UTC)
    second = datetime(2026, 11, 20, 10, 12, 13, tzinfo=UTC)
    instants = iter((first, second, second, second))

    class Clock:
        @staticmethod
        def now(timezone):
            assert timezone is UTC
            return next(instants)

    monkeypatch.setattr(app, "datetime", Clock)
    window.show()
    controller.refresh()
    time = window.findChild(QLabel, "chartTime")
    assert "11:11:12 (UTC+01:00)" in time.text()
    now_button = window.findChild(QPushButton, "nowButton")
    QTest.mouseClick(now_button, Qt.MouseButton.LeftButton)
    assert "11:12:13 (UTC+01:00)" in time.text()

    paris = Location("Paris", 48.8566, 2.3522, "Europe/Paris")
    validation_messages = []

    def enter_location():
        dialog = application.activeModalWidget()
        name, time_zone = dialog.findChildren(
            QLineEdit, options=Qt.FindChildOption.FindDirectChildrenOnly
        )
        latitude, longitude = dialog.findChildren(QDoubleSpinBox)
        apply = next(button for button in dialog.findChildren(QPushButton) if button.text() == "Apply")
        name.setText(paris.name)
        latitude.setValue(paris.latitude)
        longitude.setValue(paris.longitude)
        time_zone.setText("Invalid/Timezone")
        QTest.mouseClick(apply, Qt.MouseButton.LeftButton)
        validation_messages.append(dialog.findChild(QLabel, "errorLabel").text())
        time_zone.setText(paris.time_zone)
        QTest.mouseClick(apply, Qt.MouseButton.LeftButton)

    location_button = next(
        button for button in window.findChildren(QPushButton) if button.text() == "Change location"
    )
    QTimer.singleShot(0, enter_location)
    QTest.mouseClick(location_button, Qt.MouseButton.LeftButton)
    assert validation_messages and "IANA time zone" in validation_messages[0]
    assert paris == load_location(QSettings(settings_path, QSettings.Format.IniFormat))
    assert "Paris" in window.findChild(QLabel, "chartLocation").text()
    last_chart_time = time.text()

    def fail(request):
        raise RuntimeError("Ephemeris unavailable")

    monkeypatch.setattr(app, "calculate_chart", fail)
    QTest.mouseClick(now_button, Qt.MouseButton.LeftButton)
    assert time.text() == last_chart_time
    assert "Ephemeris unavailable" in window.findChild(QLabel, "errorLabel").text()
    window.close()


def test_change_date_resolves_dst_and_keeps_the_instant_when_relocating(application, tmp_path, monkeypatch):
    window = MainWindow(load_catalog())
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    controller = app.ChartController(window, settings, SubjectRepository(tmp_path / "subjects.sqlite3"))
    now = datetime(2026, 11, 20, 10, 11, 12, tzinfo=UTC)
    requests = []

    def record_chart(request):
        requests.append(request)
        return calculate_chart(request)

    class Clock:
        @staticmethod
        def now(timezone):
            assert timezone is UTC
            return now

    monkeypatch.setattr(app, "calculate_chart", record_chart)
    monkeypatch.setattr(app, "datetime", Clock)
    window.show()
    controller.refresh()
    title = window.findChild(QLabel, "chartTitle")
    time = window.findChild(QLabel, "chartTime")
    picker_state = {}

    def enter_date():
        dialog = application.activeModalWidget()
        date = dialog.findChild(QDateEdit)
        local_time = dialog.findChild(QTimeEdit)
        occurrence = dialog.findChild(QComboBox)
        apply = next(button for button in dialog.findChildren(QPushButton) if button.text() == "Apply")
        picker_state["initial_date"] = date.date()
        picker_state["initial_time"] = local_time.time()

        date.setDate(QDate(2024, 3, 31))
        local_time.setTime(QTime(2, 30))
        picker_state["gap_blocked"] = not apply.isEnabled()
        date.setDate(QDate(2024, 10, 27))
        picker_state["offsets"] = [occurrence.itemText(index) for index in range(occurrence.count())]
        occurrence.setCurrentIndex(1)
        QTest.mouseClick(apply, Qt.MouseButton.LeftButton)

    date_button = next(button for button in window.findChildren(QPushButton) if button.text() == "Change date")
    QTimer.singleShot(0, enter_date)
    QTest.mouseClick(date_button, Qt.MouseButton.LeftButton)
    assert picker_state["initial_date"] == QDate(2026, 11, 20)
    assert picker_state["initial_time"] == QTime(11, 11, 12)
    assert picker_state["gap_blocked"]
    assert picker_state["offsets"] == ["Earlier occurrence (UTC+02:00)", "Later occurrence (UTC+01:00)"]
    selected = datetime(2024, 10, 27, 1, 30, tzinfo=UTC)
    assert requests[-1] == ChartRequest(selected, BERLIN)
    assert title.text() == "Sky chart"
    assert "27 Oct 2024 · 02:30:00 (UTC+01:00)" in time.text()

    def cancel_date():
        dialog = application.activeModalWidget()
        picker_state["reopened_occurrence"] = dialog.findChild(QComboBox).currentIndex()
        dialog.reject()

    QTimer.singleShot(0, cancel_date)
    QTest.mouseClick(date_button, Qt.MouseButton.LeftButton)
    assert picker_state["reopened_occurrence"] == 1
    assert len(requests) == 2

    new_york = Location("New York", 40.7128, -74.0060, "America/New_York")
    controller.apply_location(new_york)
    assert requests[-1] == ChartRequest(selected, new_york)
    assert "26 Oct 2024 · 21:30:00 (UTC-04:00)" in time.text()

    QTest.mouseClick(window.findChild(QPushButton, "nowButton"), Qt.MouseButton.LeftButton)
    assert requests[-1] == ChartRequest(now, new_york)
    assert title.text() == "Current sky"
    window.close()


def _with_modal_dialog(application, activate, dialog_type, interact):
    errors = []
    opened = False

    def run():
        nonlocal opened
        dialog = application.activeModalWidget()
        try:
            assert isinstance(dialog, dialog_type)
            opened = True
            interact(dialog)
        except Exception as error:
            errors.append(error)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(run)
    timer.start(0)
    try:
        activate()
    finally:
        timer.stop()
    if errors:
        raise errors[0]
    assert opened


def _with_subject_dialog(application, window, interact):
    _with_modal_dialog(application, window.findChild(QPushButton, "saveChart").click, SubjectDialog, interact)


def _choose_page(window, text):
    button = window.findChild(QPushButton, f"navigate{text}")
    assert button.accessibleName() == text
    button.click()


def _wait_until(condition):
    deadline = monotonic() + 5
    while not condition():
        if monotonic() >= deadline:
            pytest.fail("Timed out waiting for the transit calculation")
        QTest.qWait(10)


def test_transits_empty_library_links_to_subjects_and_requires_selection(application, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    window = MainWindow(load_catalog(), settings=settings)
    controller = app.ChartController(window, settings, repository)
    window.show()
    try:
        _choose_page(window, "Transits")
        selector = window.transits.findChild(QComboBox, "transitSubject")
        calculate = window.transits.findChild(QPushButton, "calculateTransits")
        open_subjects = window.transits.findChild(QPushButton, "openTransitSubjects")
        assert window.findChild(QLabel, "transitsTitle").isVisible()
        assert window.findChild(QPushButton, "navigateTransits").isChecked()
        assert selector.count() == 1 and not calculate.isEnabled()
        assert open_subjects.isVisible()
        open_subjects.click()
        assert window.subjects.isVisible()
        assert window.findChild(QPushButton, "navigateSubjects").isChecked()

        repository.create("New subject", ChartRequest(datetime(2001, 2, 3, tzinfo=UTC), BERLIN))
        _choose_page(window, "Transits")
        assert not open_subjects.isVisible()
        assert selector.count() == 2 and selector.currentData() is None and not calculate.isEnabled()
        selector.setCurrentIndex(1)
        assert calculate.isEnabled()
    finally:
        controller.shutdown()
        window.close()


def test_transits_prefills_home_subject_and_preserves_the_chosen_instant(application, tmp_path, monkeypatch):
    instant = datetime(2026, 11, 20, 10, tzinfo=UTC)

    class Clock:
        @staticmethod
        def now(timezone):
            assert timezone is UTC
            return instant

    monkeypatch.setattr(transit_controller, "datetime", Clock)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    paris = Location("Paris", 48.8566, 2.3522, "Europe/Paris")
    save_location(settings, paris)
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    birth = ChartRequest(datetime(1990, 6, 15, 12, tzinfo=UTC), BERLIN)
    first = repository.create("Ada", birth)
    second = repository.create("Ada", birth)
    window = MainWindow(load_catalog(), settings=settings)
    controller = app.ChartController(window, settings, repository)
    window.show()
    try:
        controller.open_subject(second.id)
        _choose_page(window, "Transits")
        page = window.transits
        selector = page.findChild(QComboBox, "transitSubject")
        calculate = page.findChild(QPushButton, "calculateTransits")
        date = page.findChild(QLabel, "transitDate")
        location = page.findChild(QLabel, "transitLocation")
        results = page.findChild(QWidget, "transitResults")
        assert selector.currentData() == second.id
        first_label = selector.itemText(selector.findData(first.id))
        assert first_label != selector.currentText()
        assert "1990-06-15" in first_label and "Berlin" in first_label
        assert date.text() == "2026-11-20 11:00:00 (UTC+01:00)"
        assert location.text() == "Paris · Europe/Paris"
        assert not results.isVisible()

        def enter_repeated_time(dialog):
            dialog.findChild(QDateEdit).setDate(QDate(2026, 3, 29))
            dialog.findChild(QTimeEdit).setTime(QTime(2, 30))
            apply = _dialog_button(dialog, "Apply")
            assert not apply.isEnabled()
            dialog.findChild(QDateEdit).setDate(QDate(2026, 10, 25))
            occurrence = dialog.findChild(QComboBox)
            assert occurrence.count() == 2
            occurrence.setCurrentIndex(1)
            apply.click()

        _with_modal_dialog(
            application, page.findChild(QPushButton, "changeTransitDate").click, DateTimeDialog, enter_repeated_time,
        )
        assert date.text() == "2026-10-25 02:30:00 (UTC+01:00)"

        def choose_new_york(dialog):
            query = dialog.findChild(QLineEdit, "citySearch")
            query.setFocus()
            QTest.keyClicks(query, "New York")
            popup = query.completer().popup()
            _wait_until(popup.isVisible)
            assert "New York" in popup.model().index(0, 0).data()
            QTest.keyClick(query, Qt.Key.Key_Return)
            assert dialog.findChild(QLineEdit, "locationTimeZone").text() == "America/New_York"
            _dialog_button(dialog, "Apply").click()

        _with_modal_dialog(
            application, page.findChild(QPushButton, "changeTransitLocation").click, LocationDialog, choose_new_york,
        )
        assert date.text() == "2026-10-24 21:30:00 (UTC-04:00)"
        assert "America/New_York" in location.text()
        assert load_location(settings) == paris
        assert not results.isVisible()

        calculate.click()
        _wait_until(calculate.isEnabled)
        assert results.isVisible()
        assert page.findChild(QSvgWidget, "transitWheel").renderer().isValid()
        assert page.findChild(QTableWidget, "transitAspects").rowCount() > 0
        assert "1990-06-15 14:00:00 (UTC+02:00)" in page.findChild(QLabel, "natalComparison").text()
        assert date.text() in page.findChild(QLabel, "transitComparison").text()
        _choose_page(window, "Home")
        assert window.findChild(QLabel, "chartTitle").text() == "Ada’s natal chart"
        _choose_page(window, "Transits")
        assert selector.currentData() == second.id and results.isVisible()
        assert date.text() == "2026-10-24 21:30:00 (UTC-04:00)"
    finally:
        controller.shutdown()
        window.close()


def test_transits_keeps_previous_results_and_calculates_only_the_latest_pending_request(
    application, tmp_path, monkeypatch,
):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    subjects = [
        repository.create(name, ChartRequest(datetime(1990, 6, day, 12, tzinfo=UTC), BERLIN))
        for day, name in enumerate(("Original", "Running", "Replaced", "Latest"), start=15)
    ]
    original, running, replaced, latest = subjects
    clock = ChartRequest(datetime(2026, 11, 20, 10, tzinfo=UTC), BERLIN)
    wheel = calculate_transit(original.birth, clock).wheel_svg
    requests = []
    running_started = Event()
    running_release = Event()
    latest_started = Event()
    latest_release = Event()

    def calculate_transit_in_worker(natal, transit):
        requests.append(natal)
        if natal == running.birth:
            running_started.set()
            if not running_release.wait(8):
                raise RuntimeError("First worker did not unblock")
        elif natal == latest.birth:
            latest_started.set()
            if not latest_release.wait(8):
                raise RuntimeError("Latest worker did not unblock")
            return TransitSnapshot(natal, transit, wheel, ())
        elif natal == replaced.birth:
            raise RuntimeError("Ephemeris unavailable")
        return TransitSnapshot(natal, transit, wheel, (TransitAspect("Saturn", "Square", "Uranus", 0.144),))

    monkeypatch.setattr(transit_controller, "calculate_transit", calculate_transit_in_worker)
    window = MainWindow(load_catalog(), settings=settings)
    controller = app.ChartController(window, settings, repository)
    window.show()
    try:
        _choose_page(window, "Transits")
        page = window.transits
        selector = page.findChild(QComboBox, "transitSubject")
        calculate = page.findChild(QPushButton, "calculateTransits")
        summary = page.findChild(QLabel, "natalComparison")
        status = page.findChild(QLabel, "transitStatus")
        error = page.findChild(QLabel, "transitError")
        table = page.findChild(QTableWidget, "transitAspects")

        def submit(subject):
            selector.setCurrentIndex(selector.findData(subject.id))
            assert calculate.isEnabled()
            calculate.click()

        submit(original)
        _wait_until(calculate.isEnabled)
        original_label = summary.text()
        assert "Original" in original_label and table.item(0, 0).text() == "Saturn"

        submit(running)
        assert running_started.wait(5)
        submit(replaced)
        submit(latest)
        running_release.set()
        _wait_until(latest_started.is_set)
        assert "Showing previous comparison." in status.text()
        assert summary.text() == original_label and table.rowCount() == 1

        latest_release.set()
        _wait_until(calculate.isEnabled)
        latest_label = summary.text()
        assert "Latest" in latest_label and table.rowCount() == 0
        assert page.findChild(QLabel, "noTransitAspects").isVisible()
        assert requests == [original.birth, running.birth, latest.birth]

        submit(replaced)
        _wait_until(calculate.isEnabled)
        assert "Ephemeris unavailable" in error.text()
        assert summary.text() == latest_label and page.findChild(QSvgWidget, "transitWheel").isVisible()
        assert "Showing previous comparison." in status.text()
    finally:
        running_release.set()
        latest_release.set()
        controller.shutdown()
        window.close()


def test_transits_refreshes_subject_edits_and_clears_a_deleted_comparison(application, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    subject = repository.create("Ada", ChartRequest(datetime(1990, 6, 15, 12, tzinfo=UTC), BERLIN))
    window = MainWindow(load_catalog(), settings=settings)
    controller = app.ChartController(window, settings, repository)
    window.show()
    try:
        controller.open_subject(subject.id)
        _choose_page(window, "Transits")
        page = window.transits
        selector = page.findChild(QComboBox, "transitSubject")
        calculate = page.findChild(QPushButton, "calculateTransits")
        summary = page.findChild(QLabel, "natalComparison")
        status = page.findChild(QLabel, "transitStatus")
        results = page.findChild(QWidget, "transitResults")
        calculate.click()
        _wait_until(calculate.isEnabled)
        initial_summary = summary.text()
        assert results.isVisible() and "1990-06-15" in initial_summary

        def rename(dialog):
            dialog.findChild(QLineEdit, "subjectName").setText("Ada Lovelace")
            _dialog_button(dialog, "Save changes").click()

        _choose_page(window, "Home")
        _with_subject_dialog(application, window, rename)
        _choose_page(window, "Transits")
        assert selector.currentText() == "Ada Lovelace"
        assert summary.text() == initial_summary and not status.text()

        def change_birth(dialog):
            dialog.findChild(QDateEdit).setDate(QDate(1990, 6, 16))
            _dialog_button(dialog, "Save changes").click()

        _choose_page(window, "Home")
        _with_subject_dialog(application, window, change_birth)
        _choose_page(window, "Transits")
        assert summary.text() == initial_summary and "Showing previous comparison." in status.text()
        assert calculate.isEnabled()
        calculate.click()
        _wait_until(calculate.isEnabled)
        assert "Ada Lovelace" in summary.text() and "1990-06-16" in summary.text()

        _choose_page(window, "Subjects")
        table = window.subjects.findChild(QTableWidget, "subjectsTable")
        _with_modal_dialog(
            application, _delete_button(table, 0).click, QMessageBox,
            lambda dialog: _dialog_button(dialog, "Delete subject").click(),
        )
        _choose_page(window, "Transits")
        assert selector.currentData() is None and not calculate.isEnabled()
        assert not results.isVisible() and not summary.text()
        assert page.findChild(QPushButton, "openTransitSubjects").isVisible()
    finally:
        controller.shutdown()
        window.close()


def test_sidebar_navigation_and_preference(application, tmp_path):
    settings_path = tmp_path / "settings.ini"
    catalog = load_catalog()

    def open_window():
        settings = QSettings(str(settings_path), QSettings.Format.IniFormat)
        window = MainWindow(catalog, settings=settings)
        window.show()
        window.activateWindow()
        application.processEvents()
        return window

    window = open_window()
    toggle = window.findChild(QPushButton, "navigationToggle")
    home = window.findChild(QPushButton, "navigateHome")
    subjects = window.findChild(QPushButton, "navigateSubjects")
    assert home.isChecked() and not subjects.isChecked()
    assert (home.text(), subjects.text()) == ("Home", "Subjects")
    assert toggle.accessibleName() == toggle.toolTip() == "Collapse sidebar"

    _choose_page(window, "Subjects")
    assert window.subjects.isVisible() and subjects.isChecked() and not home.isChecked()
    toggle.setFocus()
    QTest.keyClick(toggle, Qt.Key.Key_Space)
    assert toggle.accessibleName() == toggle.toolTip() == "Expand sidebar"
    assert (home.text(), subjects.text()) == ("", "")
    assert (home.toolTip(), subjects.toolTip()) == ("Home", "Subjects")
    assert not home.icon().isNull() and not subjects.icon().isNull()
    assert window.subjects.isVisible() and subjects.isChecked()

    QTest.keyClick(toggle, Qt.Key.Key_Tab)
    assert home.hasFocus()
    QTest.keyClick(home, Qt.Key.Key_Space)
    assert not window.subjects.isVisible() and home.isChecked() and not subjects.isChecked()
    QTest.mouseClick(subjects, Qt.MouseButton.LeftButton)
    assert window.subjects.isVisible() and subjects.isChecked() and not home.isChecked()
    window.close()
    assert settings_path.is_file()

    reopened = open_window()
    toggle = reopened.findChild(QPushButton, "navigationToggle")
    home = reopened.findChild(QPushButton, "navigateHome")
    assert toggle.accessibleName() == "Expand sidebar"
    assert home.text() == "" and home.isChecked()
    QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
    assert toggle.accessibleName() == "Collapse sidebar"
    assert home.text() == "Home"
    reopened.close()

    expanded = open_window()
    assert expanded.findChild(QPushButton, "navigateHome").text() == "Home"
    expanded.close()


@pytest.mark.parametrize("window_size", [(1280, 820), (1110, 710)])
def test_sidebar_collapse_releases_chart_space(application, window_size):
    window = MainWindow(load_catalog())
    window.resize(*window_size)
    chart = calculate_chart(ChartRequest(datetime(2026, 11, 20, 10, tzinfo=UTC), BERLIN))
    window.set_chart(chart)
    window.show()
    application.processEvents()

    sidebar = window.findChild(QWidget, "navigationSidebar")
    toggle = sidebar.findChild(QPushButton, "navigationToggle")
    wheel = window.findChild(ChartView)
    tabs = window.findChild(QTabWidget)
    now = window.findChild(QPushButton, "nowButton")
    assert sidebar.width() == 168
    assert window.width() == max(window_size[0], window.minimumWidth())
    assert window.height() == window_size[1]
    assert now.isVisible() and now.parentWidget().rect().contains(now.geometry())
    expanded_width = wheel.width()

    QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
    application.processEvents()
    assert sidebar.width() == 52
    assert wheel.width() > expanded_width >= wheel.minimumWidth()
    assert tabs.width() >= tabs.minimumWidth()
    assert now.isVisible() and now.parentWidget().rect().contains(now.geometry())

    radius = min(wheel.width(), wheel.height()) * 55.5 / 122
    angle = radians(_aries_angle_in_svg(chart.wheel_svg) + 2.5)
    aries_sector = QPoint(
        round(wheel.width() / 2 + radius * cos(angle)),
        round(wheel.height() / 2 - radius * sin(angle)),
    )
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=aries_sector)
    assert tabs.tabText(tabs.currentIndex()) == "Shem angels"
    assert window.findChild(QTreeWidget).currentItem().text(0).startswith("01   Vehuiah")
    window.close()


def _dialog_button(dialog, text):
    return next(button for button in dialog.findChildren(QPushButton) if button.text() == text)


def _delete_button(table, row):
    return table.cellWidget(row, 5).findChild(QPushButton, "deleteSubject")


def test_subjects_save_restart_search_open_and_edit(application, tmp_path, monkeypatch):
    path = tmp_path / "subjects.sqlite3"
    settings_path = str(tmp_path / "settings.ini")
    saved_birth = datetime(2024, 10, 27, 1, 30, tzinfo=UTC)

    class Clock:
        @staticmethod
        def now(timezone):
            assert timezone is UTC
            return saved_birth

    monkeypatch.setattr(app, "datetime", Clock)
    repository = SubjectRepository(path)
    window = MainWindow(load_catalog())
    controller = app.ChartController(window, QSettings(settings_path, QSettings.Format.IniFormat), repository)
    window.show()
    controller.refresh()
    assert not path.exists()

    def enter_birth(dialog):
        date = dialog.findChild(QDateEdit)
        time = dialog.findChild(QTimeEdit)
        occurrence = dialog.findChild(QComboBox)
        submit = _dialog_button(dialog, "Save chart")
        assert date.date() == QDate(2024, 10, 27)
        assert time.time() == QTime(2, 30)
        assert occurrence.currentIndex() == 1
        assert not submit.isEnabled()
        dialog.findChild(QLineEdit, "subjectName").setText("  Ada  ")
        date.setDate(QDate(2024, 3, 31))
        assert not submit.isEnabled()
        date.setDate(QDate(2024, 10, 27))
        assert submit.isEnabled() and occurrence.currentIndex() == 1
        submit.click()

    _with_subject_dialog(application, window, enter_birth)
    subject, = repository.list_subjects()
    assert subject.name == "Ada"
    assert subject.birth.instant_utc == saved_birth
    assert window.findChild(QLabel, "chartTitle").text() == "Ada’s natal chart"
    assert window.findChild(QPushButton, "saveChart").text() == "Edit chart"
    duplicate = repository.create("Ada", ChartRequest(saved_birth.replace(day=28), BERLIN))
    window.close()

    window = MainWindow(load_catalog())
    settings = QSettings(settings_path, QSettings.Format.IniFormat)
    repository = SubjectRepository(path)
    controller = app.ChartController(window, settings, repository)
    window.show()
    controller.refresh()
    _choose_page(window, "Subjects")
    table = window.findChild(QTableWidget, "subjectsTable")
    search = window.findChild(QLineEdit, "subjectSearch")
    view = window.findChild(QPushButton, "viewSubject")
    search.setText("no match")
    assert table.rowCount() == 0 and not view.isEnabled()
    search.setText("aD")
    assert table.rowCount() == 2
    assert [table.horizontalHeaderItem(i).text() for i in range(table.columnCount())] == [
        "Name", "Birth date/time", "Timezone", "Notes", "Tags", "Actions",
    ]
    assert [table.item(0, i).text() for i in range(5)] == [
        "Ada", "2024-10-27 02:30:00", "Europe/Berlin", "", "",
    ]
    table.selectRow(0)
    table.setFocus()
    application.processEvents()
    QTest.keyClick(table, Qt.Key.Key_Return)
    assert not window.subjects.isVisible()
    assert window.findChild(QPushButton, "navigateHome").isChecked()
    assert not window.findChild(QPushButton, "navigateSubjects").isChecked()
    title = window.findChild(QLabel, "chartTitle")
    assert title.text() == "Ada’s natal chart"
    assert _dialog_button(window, "Change location").isHidden()
    assert _dialog_button(window, "Change date").isHidden()

    def edit_birth(dialog):
        dialog.findChild(QLineEdit, "subjectName").setText("Ada Lovelace")
        dialog.findChild(QLineEdit, "locationName").setText("New York")
        latitude, longitude = dialog.findChildren(QDoubleSpinBox)
        latitude.setValue(40.7128)
        longitude.setValue(-74.0060)
        assert dialog.findChild(QComboBox).currentIndex() == 1
        dialog.findChild(QLineEdit, "locationTimeZone").setText("America/New_York")
        assert dialog.findChild(QTimeEdit).time() == QTime(2, 30)
        _dialog_button(dialog, "Save changes").click()

    _with_subject_dialog(application, window, edit_birth)
    updated = repository.get(subject.id)
    assert updated.name == "Ada Lovelace"
    assert updated.birth.instant_utc == datetime(2024, 10, 27, 6, 30, tzinfo=UTC)
    assert updated.birth.location == Location("New York", 40.7128, -74.0060, "America/New_York")
    assert repository.get(duplicate.id) == duplicate
    assert title.text() == "Ada Lovelace’s natal chart"
    assert load_location(settings) == BERLIN

    window.findChild(QPushButton, "nowButton").click()
    assert title.text() == "Current sky"
    assert "Berlin" in window.findChild(QLabel, "chartLocation").text()
    _choose_page(window, "Subjects")
    assert search.text() == "aD"
    assert [table.item(row, 0).text() for row in range(2)] == ["Ada", "Ada Lovelace"]
    table.selectRow(0)
    view.click()
    assert title.text() == "Ada’s natal chart"
    assert "28 Oct 2024" in window.findChild(QLabel, "chartTime").text()
    _choose_page(window, "Subjects")
    application.processEvents()
    second_row = table.visualItemRect(table.item(1, 0)).center()
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=second_row)
    QTest.mouseDClick(table.viewport(), Qt.MouseButton.LeftButton, pos=second_row)
    assert title.text() == "Ada Lovelace’s natal chart"
    window.close()


def test_save_subject_notes_tags_and_cancel_an_edit(application, tmp_path):
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    seed = repository.create("Seed", birth, tags=("AntiEsp", "Espionage", "eSports", "Family_2024"))
    repository.delete(seed.id)
    window = MainWindow(load_catalog())
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    controller = app.ChartController(window, settings, repository)
    window.show()
    controller.refresh()
    notes_text = "First line\n  Second line with <b>literal text</b>"

    def fill_metadata(dialog):
        dialog.findChild(QLineEdit, "subjectName").setText("Ada")
        notes = dialog.findChild(QPlainTextEdit, "subjectNotes")
        notes.setPlainText(notes_text)
        tag_input = dialog.findChild(QLineEdit, "subjectTagInput")
        tag_input.setFocus()
        save = _dialog_button(dialog, "Save chart")

        QTest.keyClicks(tag_input, "ab-2")
        QTest.keyClick(tag_input, Qt.Key.Key_Space)
        assert tag_input.text() == "ab-2" and dialog.isVisible()
        assert any("at least three letters" in label.text() for label in dialog.findChildren(QLabel, "errorLabel"))
        tag_input.clear()
        QTest.keyClicks(tag_input, "bad!tag")
        save.click()
        assert tag_input.text() == "bad!tag" and notes.toPlainText() == notes_text and dialog.isVisible()
        tag_input.clear()

        QTest.keyClicks(tag_input, "esp")
        popup = tag_input.completer().popup()
        model = popup.model()
        assert popup.isVisible()
        assert [model.index(row, 0).data() for row in range(model.rowCount())] == ["Espionage", "eSports", "AntiEsp"]
        QTest.keyClick(popup, Qt.Key.Key_Down)
        assert popup.currentIndex().data() == "Espionage"
        QTest.keyClick(popup, Qt.Key.Key_Return)
        assert not tag_input.text() and dialog.isVisible()

        QTest.keyClicks(tag_input, "esp")
        assert model.index(0, 0).data() == "eSports"
        QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=popup.visualRect(model.index(0, 0)).center())
        assert not tag_input.text() and dialog.isVisible()

        QTest.keyClicks(tag_input, "esp")
        QTest.keyClick(popup, Qt.Key.Key_Down)
        assert popup.currentIndex().data() == "AntiEsp"
        QTest.keyClick(popup, Qt.Key.Key_Space)
        chips = dialog.findChildren(QPushButton, "subjectTagChip")
        next(chip for chip in chips if chip.accessibleName() == "Remove tag esp").click()
        QTest.keyClicks(tag_input, "anti")
        assert popup.isVisible() and not popup.currentIndex().isValid()
        QTest.keyClick(tag_input, Qt.Key.Key_Return)

        QTest.keyClicks(tag_input, "ESPORTS")
        QTest.keyClick(tag_input, Qt.Key.Key_Space)
        QTest.keyClicks(tag_input, "family_2024")
        assert repository.list_subjects() == ()
        save.click()

    _with_subject_dialog(application, window, fill_metadata)
    subject, = SubjectRepository(repository.path).list_subjects()
    assert subject.notes == notes_text
    assert subject.tags == ("anti", "Espionage", "eSports", "Family_2024")

    def cancel_metadata(dialog):
        notes = dialog.findChild(QPlainTextEdit, "subjectNotes")
        assert notes.toPlainText() == notes_text
        assert len(dialog.findChildren(QPushButton, "subjectTagChip")) == len(subject.tags)
        notes.clear()
        tag_input = dialog.findChild(QLineEdit, "subjectTagInput")
        tag_input.setFocus()
        QTest.keyClicks(tag_input, "draft")
        QTest.keyClick(tag_input, Qt.Key.Key_Return)
        _dialog_button(dialog, "Cancel").click()

    _with_subject_dialog(application, window, cancel_metadata)
    assert repository.get(subject.id) == subject
    assert "draft" not in repository.list_tags()
    window.close()


def test_metadata_only_edit_preserves_birth_precision_and_rendered_chart(application, tmp_path, monkeypatch):
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    location = replace(BERLIN, latitude=52.520012345, longitude=13.404987654)
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, 0, 123456, tzinfo=UTC), location)
    subject = repository.create("Ada", birth, notes="Old note", tags=("Original",))
    window = MainWindow(load_catalog())
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    controller = app.ChartController(window, settings, repository)
    window.show()
    controller.open_subject(subject.id)

    def unavailable(_request):
        raise RuntimeError("Metadata edit called the ephemeris.")

    rendered = []
    monkeypatch.setattr(app, "calculate_chart", unavailable)
    monkeypatch.setattr(window, "display_chart", lambda *args, **kwargs: rendered.append(args))

    def edit_metadata(dialog):
        assert dialog.findChild(QComboBox).currentIndex() == 1
        dialog.findChild(QLineEdit, "subjectName").setText("Ada Lovelace")
        dialog.findChild(QPlainTextEdit, "subjectNotes").setPlainText("New notes\nSecond line")
        dialog.findChild(QPushButton, "subjectTagChip").click()
        dialog.findChild(QLineEdit, "subjectTagInput").setText("Updated")
        _dialog_button(dialog, "Save changes").click()
        assert not dialog.isVisible()

    _with_subject_dialog(application, window, edit_metadata)
    saved = repository.get(subject.id)
    assert saved.birth == birth and saved.notes == "New notes\nSecond line" and saved.tags == ("Updated",)
    assert not rendered
    assert window.findChild(QLabel, "chartTitle").text() == "Ada Lovelace’s natal chart"
    window.close()


def test_subject_filter_and_metadata_previews_follow_the_correct_rows(application, tmp_path):
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    birth = ChartRequest(datetime(2024, 10, 27, 1, 30, tzinfo=UTC), BERLIN)
    first = repository.create("Ada", birth, notes="First note\nSecond line", tags=("Family_2024", "Friend", "Student"))
    second_birth = ChartRequest(birth.instant_utc.replace(day=28), BERLIN)
    second = repository.create("Ada", second_birth, notes="Another note")
    repository.create("Family Names", birth)
    window = MainWindow(load_catalog())
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    app.ChartController(window, settings, repository)
    window.show()
    _choose_page(window, "Subjects")
    table = window.findChild(QTableWidget, "subjectsTable")
    search = window.findChild(QLineEdit, "subjectSearch")
    menu = window.findChild(QPushButton, "subjectFilter").menu()
    name_mode, tag_mode = menu.actions()

    def matched_ids():
        return [table.item(row, 0).data(Qt.ItemDataRole.UserRole) for row in range(table.rowCount())]

    assert name_mode.isChecked()
    search.setText("ada")
    assert matched_ids() == [first.id, second.id]
    tag_mode.trigger()
    assert not search.text() and search.placeholderText() == "Search by tag" and table.rowCount() == 3
    search.setText("AMILy_")
    assert matched_ids() == [first.id]
    _choose_page(window, "Home")
    _choose_page(window, "Subjects")
    assert tag_mode.isChecked() and search.text() == "AMILy_" and matched_ids() == [first.id]
    name_mode.trigger()
    assert not search.text() and search.accessibleName() == "Search subjects by name"

    header = table.horizontalHeader()
    label = table.cellWidget(0, 4).findChild(QLabel)
    tags_metrics = label.fontMetrics()
    for column in (3, 4):
        header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(column, tags_metrics.horizontalAdvance(", ".join(first.tags)) + 20)
    application.processEvents()
    first_note = table.cellWidget(0, 3)
    first_tags = table.cellWidget(0, 4)
    second_note = table.cellWidget(1, 3)
    assert first_note.findChild(QLabel).text() == "First note"
    assert first_tags.findChild(QLabel).text() == ", ".join(first.tags)
    assert first_tags.findChild(QToolButton).isHidden()
    assert second_note.findChild(QToolButton).isHidden()

    header.resizeSection(4, tags_metrics.horizontalAdvance(first.tags[0]) + 45)
    header.resizeSection(3, 55)
    application.processEvents()
    assert first_tags.findChild(QToolButton).isVisible()
    assert first_tags.findChild(QLabel).text() in first.tags
    assert second_note.findChild(QToolButton).isVisible()
    table.setFocus()
    QTest.keyClick(table, Qt.Key.Key_Tab)
    assert first_note.findChild(QToolButton).hasFocus()

    def check_popup(dialog, expected):
        editor = dialog.findChild(QPlainTextEdit)
        assert editor.isReadOnly() and editor.toPlainText() == expected
        QTest.keyClick(dialog, Qt.Key.Key_Escape)

    for cell, expected in ((first_note, first.notes), (second_note, second.notes), (first_tags, "\n".join(first.tags))):
        more = cell.findChild(QToolButton)
        application.setActiveWindow(window)
        more.setFocus()
        assert more.hasFocus()
        _with_modal_dialog(
            application, lambda: QTest.keyClick(more, Qt.Key.Key_Space), QDialog,
            lambda dialog: check_popup(dialog, expected),
        )
        assert window.subjects.isVisible()
    window.close()


def test_delete_subject_targets_its_row_and_preserves_filtered_library(application, tmp_path):
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    instant = datetime(2024, 10, 27, 1, 30, tzinfo=UTC)
    first = repository.create("Ada", ChartRequest(instant, BERLIN))
    second = repository.create("Ada", ChartRequest(instant.replace(day=28), BERLIN))
    unrelated = repository.create("Grace", ChartRequest(instant, BERLIN))
    window = MainWindow(load_catalog())
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    controller = app.ChartController(window, settings, repository)
    window.show()
    controller.open_subject(second.id)
    _choose_page(window, "Subjects")
    table = window.findChild(QTableWidget, "subjectsTable")
    search = window.findChild(QLineEdit, "subjectSearch")
    search.setText("aD")
    table.setCurrentCell(1, 0)
    table.setFocus()
    application.processEvents()
    first_delete = _delete_button(table, 0)
    QTest.keyClick(table, Qt.Key.Key_Tab)
    assert first_delete.hasFocus()

    def check_default(dialog):
        assert dialog.text().startswith("Delete Ada from Subjects?")
        assert "2024-10-27 02:30:00 (UTC+01:00)" in dialog.text()
        assert "Europe/Berlin\nBerlin" in dialog.text()
        assert "permanently" in dialog.informativeText()
        assert dialog.defaultButton() is dialog.button(QMessageBox.StandardButton.Cancel)
        QTest.keyClick(dialog, Qt.Key.Key_Return)

    _with_modal_dialog(
        application, lambda: QTest.keyClick(first_delete, Qt.Key.Key_Return), QMessageBox, check_default,
    )
    _with_modal_dialog(
        application, first_delete.click, QMessageBox, lambda dialog: QTest.keyClick(dialog, Qt.Key.Key_Escape),
    )
    _with_modal_dialog(application, first_delete.click, QMessageBox, lambda dialog: dialog.close())
    assert window.subjects.isVisible()
    assert repository.get(first.id) == first
    assert table.rowCount() == 2

    def confirm(dialog):
        _dialog_button(dialog, "Delete subject").click()

    _with_modal_dialog(
        application, lambda: QTest.mouseClick(first_delete, Qt.MouseButton.LeftButton), QMessageBox, confirm,
    )
    assert window.subjects.isVisible() and search.text() == "aD"
    assert table.rowCount() == 1
    selection, = table.selectionModel().selectedRows(0)
    assert selection.data(Qt.ItemDataRole.UserRole) == second.id
    reopened = SubjectRepository(repository.path)
    assert set(reopened.list_subjects()) == {second, unrelated}
    assert window.findChild(QLabel, "chartTitle").text() == "Ada’s natal chart"

    _with_modal_dialog(application, _delete_button(table, 0).click, QMessageBox, confirm)
    assert table.rowCount() == 0 and search.text() == "aD"
    empty = window.subjects.findChild(QLabel, "mutedLabel")
    assert empty.isVisible() and empty.text() == "No subjects match your search."
    assert not window.findChild(QPushButton, "viewSubject").isEnabled()
    assert reopened.list_subjects() == (unrelated,)
    window.close()


def test_delete_open_subject_keeps_unsaved_chart_and_remembered_location(application, tmp_path, monkeypatch):
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    tokyo = Location("Tokyo", 35.6762, 139.6503, "Asia/Tokyo")
    birth = ChartRequest(datetime(1990, 6, 5, 10, tzinfo=UTC), tokyo)
    subject = repository.create("Elena", birth)
    window = MainWindow(load_catalog())
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    controller = app.ChartController(window, settings, repository)
    window.show()
    controller.open_subject(subject.id)
    title = window.findChild(QLabel, "chartTitle")
    time = window.findChild(QLabel, "chartTime").text()
    location = window.findChild(QLabel, "chartLocation").text()
    save = window.findChild(QPushButton, "saveChart")
    _choose_page(window, "Subjects")
    table = window.findChild(QTableWidget, "subjectsTable")
    table.selectRow(0)
    error = window.subjects.findChild(QLabel, "subjectLibraryError")

    def confirm(dialog):
        _dialog_button(dialog, "Delete subject").click()

    def fail_write(subject_id):
        assert subject_id == subject.id
        raise SubjectStoreError("The database is unavailable.")

    def fail_calculation(request):
        pytest.fail("Deleting a subject should reuse the rendered chart.")

    with monkeypatch.context() as patch:
        patch.setattr(repository, "delete", fail_write)
        _with_modal_dialog(application, _delete_button(table, 0).click, QMessageBox, confirm)
    assert error.isVisible() and "database is unavailable" in error.text()
    assert table.selectedItems() and repository.get(subject.id) == subject
    assert title.text() == "Elena’s natal chart" and save.text() == "Edit chart"

    with monkeypatch.context() as patch:
        patch.setattr(app, "calculate_chart", fail_calculation)
        _with_modal_dialog(application, _delete_button(table, 0).click, QMessageBox, confirm)
    assert repository.list_subjects() == ()
    assert window.subjects.isVisible() and error.isHidden()
    empty = window.subjects.findChild(QLabel, "mutedLabel")
    assert empty.isVisible() and empty.text() == "No saved subjects yet."

    _choose_page(window, "Home")
    assert title.text() == "Sky chart" and save.text() == "Save chart"
    assert window.findChild(QLabel, "chartTime").text() == time
    assert window.findChild(QLabel, "chartLocation").text() == location
    change_date = _dialog_button(window, "Change date")
    change_location = _dialog_button(window, "Change location")
    assert change_date.isVisible() and change_location.isVisible()

    def check_location(dialog):
        assert dialog.findChild(QLineEdit, "locationName").text() == "Tokyo"
        assert dialog.findChild(QLineEdit, "locationTimeZone").text() == "Asia/Tokyo"

    _with_modal_dialog(application, change_location.click, LocationDialog, check_location)
    _with_modal_dialog(application, change_date.click, DateTimeDialog, lambda dialog: _dialog_button(dialog, "Apply").click())
    assert window.findChild(QLabel, "chartLocation").text() == location

    def save_again(dialog):
        check_location(dialog)
        name = dialog.findChild(QLineEdit, "subjectName")
        assert not name.text()
        name.setText("Elena")
        _dialog_button(dialog, "Save chart").click()

    _with_subject_dialog(application, window, save_again)
    saved, = repository.list_subjects()
    assert saved.id != subject.id and saved.birth == birth
    window.findChild(QPushButton, "nowButton").click()
    assert title.text() == "Current sky"
    assert "Berlin" in window.findChild(QLabel, "chartLocation").text()
    assert load_location(settings) == BERLIN
    window.close()


def test_failed_subject_operations_keep_inputs_and_home_chart(application, tmp_path, monkeypatch):
    window = MainWindow(load_catalog())
    path = tmp_path / "subjects.sqlite3"
    repository = SubjectRepository(path)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    controller = app.ChartController(window, settings, repository)
    window.show()
    controller.refresh()
    page = window.subjects
    _choose_page(window, "Subjects")
    assert page.findChild(QTableWidget).rowCount() == 0
    assert not page.findChild(QPushButton, "viewSubject").isEnabled()
    _choose_page(window, "Home")
    original = window.findChild(QLabel, "chartTime").text()

    def fail_write(name, request, *, notes, tags):
        raise SubjectStoreError("The database is unavailable.")

    def try_saving(dialog):
        name = dialog.findChild(QLineEdit, "subjectName")
        name.setText("Elena")
        notes = dialog.findChild(QPlainTextEdit, "subjectNotes")
        notes.setPlainText("Draft note")
        dialog.findChild(QLineEdit, "subjectTagInput").setText("Draft")
        save = _dialog_button(dialog, "Save chart")
        error = dialog.findChild(QLabel, "errorLabel")
        with monkeypatch.context() as patch:
            patch.setattr(app, "calculate_chart", lambda request: replace(calculate_chart(request), wheel_svg=b""))
            save.click()
            assert "could not load" in error.text()
            assert dialog.isVisible() and name.text() == "Elena"
            assert repository.list_subjects() == ()
        with monkeypatch.context() as patch:
            patch.setattr(repository, "create", fail_write)
            save.click()
            assert "database is unavailable" in error.text()
            assert dialog.isVisible() and name.text() == "Elena"
            assert notes.toPlainText() == "Draft note"
            assert dialog.findChild(QPushButton, "subjectTagChip").accessibleName() == "Remove tag Draft"
        _dialog_button(dialog, "Cancel").click()

    _with_subject_dialog(application, window, try_saving)
    assert repository.list_subjects() == ()
    assert repository.list_tags() == ()
    assert window.findChild(QLabel, "chartTime").text() == original
    subject = repository.create("Elena", ChartRequest(datetime(1990, 6, 5, 10, tzinfo=UTC), BERLIN))
    _choose_page(window, "Subjects")
    page.findChild(QTableWidget).selectRow(0)

    def fail_calculation(request):
        raise RuntimeError("Ephemeris unavailable.")

    monkeypatch.setattr(app, "calculate_chart", fail_calculation)
    page.findChild(QPushButton, "viewSubject").click()
    assert page.isVisible()
    assert "Ephemeris unavailable" in page.findChild(QLabel, "subjectLibraryError").text()
    assert repository.get(subject.id) == subject
    _choose_page(window, "Home")
    assert window.findChild(QLabel, "chartTime").text() == original
    window.close()


@pytest.mark.parametrize("mode", ["location", "save", "edit"])
def test_city_picker_fills_location_and_accepts_manual_overrides(application, tmp_path, mode):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    repository = SubjectRepository(tmp_path / "subjects.sqlite3")
    window = MainWindow(load_catalog())
    controller = app.ChartController(window, settings, repository)
    window.show()
    if mode == "edit":
        subject = repository.create("Existing", ChartRequest(datetime(2000, 6, 20, 10, tzinfo=UTC), BERLIN))
        controller.open_subject(subject.id)
    else:
        controller.refresh()
    errors = []

    def choose_location(dialog):
        query = dialog.findChild(QLineEdit, "citySearch")
        query.setFocus()
        QTest.keyClicks(query, "Tokyo")
        QTest.qWait(200)
        popup = query.completer().popup()
        assert popup.isVisible()
        first = popup.model().index(0, 0)
        assert "Tokyo, Japan" in first.data()
        if mode == "location":
            popup.setCurrentIndex(first)
            QTest.keyClick(query, Qt.Key.Key_Return)
            assert dialog.isVisible()
        else:
            QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=popup.visualRect(first).center())
        name = dialog.findChild(QLineEdit, "locationName")
        zone = dialog.findChild(QLineEdit, "locationTimeZone")
        latitude, longitude = dialog.findChildren(QDoubleSpinBox)
        assert "Tokyo, Japan" in name.text()
        assert zone.text() == "Asia/Tokyo"
        assert latitude.value() == pytest.approx(35.6895, abs=0.02)
        assert longitude.value() == pytest.approx(139.6917, abs=0.02)
        name.setText("Tokyo hospital")
        latitude.setValue(35.7)
        zone.setText("Japan")

    def interact(dialog):
        time = dialog.findChild(QTimeEdit)
        birth_time = time.time() if time is not None else None
        choose_location(dialog)
        if mode == "location":
            _dialog_button(dialog, "Apply").click()
        else:
            assert time.time() == birth_time
            dialog.findChild(QLineEdit, "subjectName").setText("Tokyo subject")
            action = "Save chart" if mode == "save" else "Save changes"
            _dialog_button(dialog, action).click()

    def change_location():
        dialog = application.activeModalWidget()
        try:
            interact(dialog)
        except Exception as error:
            errors.append(error)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    if mode == "location":
        QTimer.singleShot(0, change_location)
        _dialog_button(window, "Change location").click()
        if errors:
            raise errors[0]
        location = load_location(settings)
    else:
        _with_subject_dialog(application, window, interact)
        saved, = repository.list_subjects()
        if mode == "edit":
            assert saved.id == subject.id
        location = saved.birth.location
    assert location.name == "Tokyo hospital"
    assert location.latitude == 35.7
    assert location.time_zone == "Japan"
    window.close()
