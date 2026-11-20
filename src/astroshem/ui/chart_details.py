from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QPainter, QPaintEvent
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QScrollArea,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..astrology.models import ChartPosition, ChartSnapshot


def section_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("sectionLabel")
    return label


def _coordinates_text(point: ChartPosition) -> str:
    seconds_total = min(round(point.sign_degree * 3600), 30 * 3600 - 1)
    degrees, remainder = divmod(seconds_total, 3600)
    minutes, seconds = divmod(remainder, 60)
    motion = " ℞" if point.retrograde else ""
    return f"{degrees}°{minutes:02d}′{seconds:02d}″ {point.sign[:3]}{motion}"


class AspectGrid(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.renderer: QSvgRenderer | None = None
        self.setMinimumHeight(188)
        self.setAccessibleName("Triangular aspect grid")

    def paintEvent(self, event: QPaintEvent) -> None:
        if self.renderer is None:
            return
        view_box = self.renderer.viewBoxF()
        scale = min(self.width() / view_box.width(), self.height() / view_box.height())
        width = view_box.width() * scale
        height = view_box.height() * scale
        bounds = QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.renderer.render(painter, bounds)


class ChartDetails(QScrollArea):
    def __init__(self) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        self.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(14, 14, 14, 16)
        layout.setSpacing(10)

        self._phase = QLabel()
        self._configuration = QLabel()
        self._configuration.setWordWrap(True)
        self._configuration.setObjectName("mutedLabel")
        layout.addWidget(self._phase)
        layout.addWidget(self._configuration)

        columns = QHBoxLayout()
        columns.setSpacing(12)
        self._positions = self._add_table(columns, "Positions", "Point")
        self._cusps = self._add_table(columns, "House cusps", "House")
        layout.addLayout(columns)

        self._elements = QLabel()
        self._modalities = QLabel()
        summary = QVBoxLayout()
        summary.setSpacing(6)
        for title, display in (("Elements", self._elements), ("Modalities", self._modalities)):
            display.setWordWrap(True)
            summary.addWidget(section_label(title))
            summary.addWidget(display)
        summary.addStretch()

        aspects_column = QVBoxLayout()
        aspects_column.setSpacing(6)
        aspects_column.addWidget(section_label("Aspects"))
        self._aspects = AspectGrid()
        aspects_column.addWidget(self._aspects)
        overview = QHBoxLayout()
        overview.setSpacing(12)
        overview.addLayout(summary, 2)
        overview.addLayout(aspects_column, 3)
        layout.addLayout(overview)
        layout.addStretch()

    @staticmethod
    def _add_table(columns: QHBoxLayout, title: str, first_column: str) -> QTableWidget:
        column = QVBoxLayout()
        column.setSpacing(6)
        column.addWidget(section_label(title))
        table = QTableWidget(0, 2)
        table.setAccessibleName(title)
        table.setHorizontalHeaderLabels([first_column, "Zodiac position"])
        table.horizontalHeader().hide()
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(23)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setShowGrid(False)
        table.setAlternatingRowColors(True)
        column.addWidget(table)
        column.addStretch()
        columns.addLayout(column, 3 if first_column == "Point" else 2)
        return table

    @staticmethod
    def _fill_table(table: QTableWidget, positions: tuple[ChartPosition, ...]) -> None:
        table.setRowCount(len(positions))
        for row, point in enumerate(positions):
            label = QTableWidgetItem(point.label)
            coordinate = QTableWidgetItem(_coordinates_text(point))
            coordinate.setToolTip(f"{point.sign} · {point.longitude:.4f}° ecliptic longitude")
            coordinate.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, 0, label)
            table.setItem(row, 1, coordinate)
        table.setFixedHeight(sum(table.rowHeight(row) for row in range(len(positions))) + 2)

    def set_chart(self, chart: ChartSnapshot, aspects: QSvgRenderer) -> None:
        self._fill_table(self._positions, chart.positions)
        self._fill_table(self._cusps, chart.cusps)
        self._phase.setText(f"Moon phase · {chart.lunar_phase}")
        house_system = chart.house_system
        if house_system != chart.requested_house_system:
            house_system += f" (requested {chart.requested_house_system})"
        self._configuration.setText(f"{chart.zodiac} · {house_system} · {chart.perspective}")
        for display, distribution in ((self._elements, chart.elements), (self._modalities, chart.modalities)):
            display.setText(
                "  ·  ".join(f"{label}\N{NO-BREAK SPACE}{value:g}%" for label, value in distribution)
            )
        self._aspects.renderer = aspects
        self._aspects.update()
