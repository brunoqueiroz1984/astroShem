from datetime import UTC, datetime
from math import atan2, cos, degrees, radians, sin
import os
import re
from xml.etree import ElementTree

from PyQt6.QtCore import QDate, QPoint, QSettings, Qt, QTime, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDoubleSpinBox, QLabel, QLineEdit,
    QPushButton, QTabWidget, QTimeEdit, QTreeWidget,
)
import pytest

from astroshem import app
from astroshem.astrology.kerykeion_adapter import calculate_chart
from astroshem.astrology.models import BERLIN, ChartRequest, Location
from astroshem.settings import load_location
from astroshem.shem.catalog import load_catalog
from astroshem.ui.chart_view import ChartView
from astroshem.ui.main_window import MainWindow
from astroshem.ui.style import DARK_STYLE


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
    window.findChild(QCheckBox).setChecked(False)
    QTest.mouseClick(wheel, Qt.MouseButton.LeftButton, pos=aries_sector)
    assert wheel._selected == 2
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


def test_now_settings_and_failed_calculation(application, tmp_path, monkeypatch):
    settings_path = str(tmp_path / "settings.ini")
    settings = QSettings(settings_path, QSettings.Format.IniFormat)
    window = MainWindow(load_catalog())
    controller = app.ChartController(window, settings)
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
    controller = app.ChartController(window, settings)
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
