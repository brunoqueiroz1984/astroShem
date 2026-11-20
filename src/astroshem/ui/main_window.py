from PyQt6.QtCore import QByteArray, Qt, pyqtSignal
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QMainWindow, QPushButton, QSplitter,
    QTabWidget, QVBoxLayout, QWidget,
)

from ..astrology.models import BERLIN, ChartSnapshot
from ..shem.catalog import Catalog
from .chart_details import ChartDetails
from .chart_view import ChartView
from .shem_panel import ShemPanel


class MainWindow(QMainWindow):
    now_requested = pyqtSignal()
    date_requested = pyqtSignal()
    location_requested = pyqtSignal()

    def __init__(self, catalog: Catalog) -> None:
        super().__init__()
        self.setWindowTitle("AstroShem")
        self.resize(1280, 820)

        contents = QWidget()
        self.setCentralWidget(contents)
        layout = QVBoxLayout(contents)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        header, ring_toggle = self._build_header()
        layout.addLayout(header)
        layout.addLayout(self._build_chart_metadata())

        self._message = QLabel()
        self._message.setObjectName("errorLabel")
        self._message.setWordWrap(True)
        self._message.setTextFormat(Qt.TextFormat.PlainText)
        self._message.hide()
        layout.addWidget(self._message)

        layout.addWidget(self._build_main_content(catalog), 1)
        ring_toggle.toggled.connect(self._wheel.set_ring_visible)
        self._has_chart = False

    def _build_header(self) -> tuple[QHBoxLayout, QCheckBox]:
        self._title = QLabel("Current sky")
        self._title.setObjectName("chartTitle")
        now_button = QPushButton("Now")
        now_button.setObjectName("nowButton")
        now_button.setToolTip("Calculate a chart for the current time")
        now_button.clicked.connect(self.now_requested)
        date_button = QPushButton("Change date")
        date_button.clicked.connect(self.date_requested)
        location_button = QPushButton("Change location")
        location_button.clicked.connect(self.location_requested)
        ring_toggle = QCheckBox("Shem ring")
        ring_toggle.setChecked(True)

        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(self._title, 1)
        header.addWidget(ring_toggle)
        header.addSpacing(8)
        header.addWidget(location_button)
        header.addWidget(date_button)
        header.addWidget(now_button)
        return header, ring_toggle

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

    def set_chart(self, chart: ChartSnapshot, *, is_current: bool = True) -> None:
        wheel = QSvgRenderer(QByteArray(chart.wheel_svg))
        grid = QSvgRenderer(QByteArray(chart.aspect_grid_svg))
        if not all(svg.isValid() and not svg.viewBoxF().isEmpty() for svg in (wheel, grid)):
            raise ValueError("Qt could not load the astrology chart SVG.")

        local_time = chart.request.local_time
        offset = local_time.strftime("%:z")
        location = chart.request.location
        location_name = f"{location.name} (preset)" if location == BERLIN else location.name
        latitude = f"{abs(location.latitude):.4f}° {'N' if location.latitude >= 0 else 'S'}"
        longitude = f"{abs(location.longitude):.4f}° {'E' if location.longitude >= 0 else 'W'}"

        self._wheel.set_chart(wheel, chart.seventh_cusp)
        self._details.set_chart(chart, grid)
        self._title.setText("Current sky" if is_current else "Sky chart")
        self._time.setText(f"{local_time:%a, %d %b %Y · %H:%M:%S} (UTC{offset})")
        self._location.setText(f"{location_name}   ·   {latitude}, {longitude}   ·   {location.time_zone}")
        self._has_chart = True
        self._message.hide()

    def _open_angel(self, number: int) -> None:
        self._tabs.setCurrentWidget(self._shem)
        self._shem.select_angel(number)
