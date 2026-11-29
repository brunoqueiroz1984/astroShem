from dataclasses import dataclass

from PyQt6.QtCore import QByteArray, QSettings, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QMainWindow, QPushButton, QSizePolicy,
    QSplitter, QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from ..astrology.models import BERLIN, ChartSnapshot
from ..shem.catalog import Catalog
from .chart_details import ChartDetails
from .chart_view import ChartView
from .navigation_sidebar import NavigationSidebar, Page
from .shem_panel import ShemPanel
from .subjects_page import SubjectsPage
from .transits_page import TransitsPage


@dataclass(frozen=True, slots=True)
class PreparedChart:
    snapshot: ChartSnapshot
    wheel: QSvgRenderer
    grid: QSvgRenderer


class MainWindow(QMainWindow):
    now_requested = pyqtSignal()
    date_requested = pyqtSignal()
    location_requested = pyqtSignal()
    save_chart_requested = pyqtSignal()
    subjects_requested = pyqtSignal()
    transits_requested = pyqtSignal()

    def __init__(self, catalog: Catalog, *, settings: QSettings | None = None) -> None:
        super().__init__()
        self.setWindowTitle("AstroShem")
        self.resize(1280, 820)

        central = QWidget()
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        self._navigation = NavigationSidebar(settings)
        self._navigation.page_requested.connect(self._show_page)
        shell.addWidget(self._navigation)

        contents = QWidget()
        shell.addWidget(contents, 1)
        layout = QVBoxLayout(contents)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        home_header = QWidget()
        header, shem_toggle, decan_toggle = self._build_header()
        home_header.setLayout(header)
        subjects_header = QLabel("Subjects")
        subjects_header.setObjectName("subjectsTitle")
        transits_header = QLabel("Transits")
        transits_header.setObjectName("transitsTitle")
        self._headers = QStackedWidget()
        self._headers.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self._headers)

        self._home = QWidget()
        home_layout = QVBoxLayout(self._home)
        home_layout.setContentsMargins(0, 0, 0, 0)
        home_layout.setSpacing(14)
        home_layout.addLayout(self._build_chart_metadata())

        self._message = QLabel()
        self._message.setObjectName("errorLabel")
        self._message.setWordWrap(True)
        self._message.setTextFormat(Qt.TextFormat.PlainText)
        self._message.hide()
        home_layout.addWidget(self._message)

        home_layout.addWidget(self._build_main_content(catalog), 1)
        clear_wheel = QShortcut(QKeySequence(Qt.Key.Key_Escape), self._home)
        clear_wheel.activated.connect(self._wheel.clear_wheel_selection)
        self.subjects = SubjectsPage()
        self.transits = TransitsPage()
        self.transits.subjects_requested.connect(self.show_subjects)
        self._pages = QStackedWidget()
        self._destinations = {
            Page.HOME: (home_header, self._home),
            Page.SUBJECTS: (subjects_header, self.subjects),
            Page.TRANSITS: (transits_header, self.transits),
        }
        for page_header, content in self._destinations.values():
            self._headers.addWidget(page_header)
            self._pages.addWidget(content)
        layout.addWidget(self._pages, 1)
        shem_toggle.toggled.connect(self._wheel.set_ring_visible)
        decan_toggle.toggled.connect(self._wheel.set_decans_visible)
        self._has_chart = False
        self.show_home()

    def show_home(self) -> None:
        self._show_page(Page.HOME)

    def show_subjects(self) -> None:
        self._show_page(Page.SUBJECTS)

    def show_transits(self) -> None:
        self._show_page(Page.TRANSITS)

    def _show_page(self, page: Page) -> None:
        header, content = self._destinations[page]
        self._headers.setCurrentWidget(header)
        self._pages.setCurrentWidget(content)
        self._navigation.set_active_page(page)
        if page == Page.SUBJECTS:
            self.subjects_requested.emit()
        elif page == Page.TRANSITS:
            self.transits_requested.emit()

    def _build_header(self) -> tuple[QHBoxLayout, QCheckBox, QCheckBox]:
        self._title = QLabel("Current sky")
        self._title.setObjectName("chartTitle")
        self._title.setTextFormat(Qt.TextFormat.PlainText)
        self._title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        now_button = QPushButton("Now")
        now_button.setObjectName("nowButton")
        now_button.setToolTip("Calculate a chart for the current time")
        now_button.clicked.connect(self.now_requested)
        self._date_button = QPushButton("Change date")
        self._date_button.clicked.connect(self.date_requested)
        self._location_button = QPushButton("Change location")
        self._location_button.clicked.connect(self.location_requested)
        self._save_button = QPushButton("Save chart")
        self._save_button.setObjectName("saveChart")
        self._save_button.setEnabled(False)
        self._save_button.clicked.connect(self.save_chart_requested)
        shem_toggle = QCheckBox("Shem ring")
        shem_toggle.setObjectName("shemRingToggle")
        shem_toggle.setChecked(True)
        decan_toggle = QCheckBox("Decan ring")
        decan_toggle.setObjectName("decanRingToggle")
        decan_toggle.setToolTip("Show Chaldean faces and their planetary rulers")

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        header.addWidget(self._title, 1)
        header.addWidget(shem_toggle)
        header.addWidget(decan_toggle)
        header.addSpacing(8)
        header.addWidget(self._location_button)
        header.addWidget(self._date_button)
        header.addWidget(self._save_button)
        header.addWidget(now_button)
        return header, shem_toggle, decan_toggle

    def _build_chart_metadata(self) -> QVBoxLayout:
        self._time = QLabel("Calculating current chart…")
        self._time.setObjectName("chartTime")
        self._location = QLabel()
        self._location.setTextFormat(Qt.TextFormat.PlainText)
        self._location.setObjectName("chartLocation")
        self._location.setWordWrap(True)
        metadata = QVBoxLayout()
        metadata.setSpacing(4)
        metadata.addWidget(self._time)
        metadata.addWidget(self._location)
        return metadata

    def _build_main_content(self, catalog: Catalog) -> QSplitter:
        self._wheel = ChartView(catalog)
        self._details = ChartDetails()
        self._shem = ShemPanel(catalog)
        self._tabs = QTabWidget()
        self._tabs.setMinimumWidth(420)
        self._tabs.addTab(self._details, "Chart details")
        self._tabs.addTab(self._shem, "Shem angels")
        self._wheel.angel_clicked.connect(self._open_angel)
        self._wheel.angel_clear_requested.connect(self._shem.clear_angel)
        self._shem.angel_changed.connect(self._wheel.set_selected_angel)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._wheel)
        splitter.addWidget(self._tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([750, 435])
        return splitter

    def show_error(self, message: str) -> None:
        if not self._has_chart:
            self._time.setText("Chart unavailable")
        self._message.setText(message)
        self._message.show()

    @staticmethod
    def prepare_chart(chart: ChartSnapshot) -> PreparedChart:
        wheel = QSvgRenderer(QByteArray(chart.wheel_svg))
        grid = QSvgRenderer(QByteArray(chart.aspect_grid_svg))
        if not all(svg.isValid() and not svg.viewBoxF().isEmpty() for svg in (wheel, grid)):
            raise ValueError("Qt could not load the astrology chart SVG.")
        return PreparedChart(chart, wheel, grid)

    def set_chart(self, chart: ChartSnapshot, *, is_current: bool = True) -> None:
        self.display_chart(self.prepare_chart(chart), is_current=is_current)

    def display_chart(
        self, prepared: PreparedChart, *, is_current: bool = False, subject_name: str | None = None,
    ) -> None:
        chart = prepared.snapshot
        local_time = chart.request.local_time
        offset = local_time.strftime("%:z")
        location = chart.request.location
        saved = subject_name is not None
        location_name = f"{location.name} (preset)" if not saved and location == BERLIN else location.name
        latitude = f"{abs(location.latitude):.4f}° {'N' if location.latitude >= 0 else 'S'}"
        longitude = f"{abs(location.longitude):.4f}° {'E' if location.longitude >= 0 else 'W'}"

        self._wheel.set_chart(prepared.wheel, chart)
        self._details.set_chart(chart, prepared.grid)
        self._set_chart_mode(is_current=is_current, subject_name=subject_name)
        self._time.setText(f"{local_time:%a, %d %b %Y · %H:%M:%S} (UTC{offset})")
        self._location.setText(f"{location_name}   ·   {latitude}, {longitude}   ·   {location.time_zone}")
        self._has_chart = True
        self._message.hide()

    def detach_subject_chart(self) -> None:
        self._set_chart_mode(is_current=False, subject_name=None)

    def update_subject_title(self, subject_name: str) -> None:
        self._set_chart_mode(is_current=False, subject_name=subject_name)
        self._message.hide()

    def _set_chart_mode(self, *, is_current: bool, subject_name: str | None) -> None:
        saved = subject_name is not None
        title = "Current sky" if is_current else "Sky chart"
        if saved:
            title = f"{subject_name}’s natal chart"
        self._title.setText(title)
        self._save_button.setText("Edit chart" if saved else "Save chart")
        self._save_button.setEnabled(True)
        self._date_button.setVisible(not saved)
        self._location_button.setVisible(not saved)

    def _open_angel(self, number: int) -> None:
        self._tabs.setCurrentWidget(self._shem)
        self._shem.select_angel(number)
