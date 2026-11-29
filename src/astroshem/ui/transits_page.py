from collections import Counter

from PyQt6.QtCore import QByteArray, QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..astrology.models import ChartRequest, TransitSnapshot
from ..subjects import Subject


def _label(name: str, text: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def _local_time(request: ChartRequest) -> str:
    local = request.local_time
    return f"{local:%Y-%m-%d %H:%M:%S} (UTC{local:%:z})"


class TransitsPage(QWidget):
    subjects_requested = pyqtSignal()
    subject_changed = pyqtSignal(object)
    date_requested = pyqtSignal()
    location_requested = pyqtSignal()
    calculate_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("transitsPage")

        self._subject = QComboBox()
        self._subject.setObjectName("transitSubject")
        self._subject.setAccessibleName("Natal subject")
        self._subject.setMinimumContentsLength(24)
        self._subject.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._subject.currentIndexChanged.connect(
            lambda: self.subject_changed.emit(self._subject.currentData())
        )

        self._date = _label("transitDate")
        self._location = _label("transitLocation")
        self._date_button = QPushButton("Change date and time")
        self._date_button.setObjectName("changeTransitDate")
        self._date_button.clicked.connect(self.date_requested)
        self._location_button = QPushButton("Change location")
        self._location_button.setObjectName("changeTransitLocation")
        self._location_button.clicked.connect(self.location_requested)
        self._calculate = QPushButton("Calculate")
        self._calculate.setObjectName("calculateTransits")
        self._calculate.clicked.connect(self.calculate_requested)
        self._calculate.setEnabled(False)

        form = QFormLayout()
        form.addRow("Natal &subject", self._subject)
        date = QHBoxLayout()
        date.addWidget(self._date, 1)
        date.addWidget(self._date_button)
        form.addRow("Transit date and time", date)
        location = QHBoxLayout()
        location.addWidget(self._location, 1)
        location.addWidget(self._location_button)
        form.addRow("Transit location", location)

        self._open_subjects = QPushButton("Open Subjects")
        self._open_subjects.setObjectName("openTransitSubjects")
        self._open_subjects.clicked.connect(self.subjects_requested)
        self._open_subjects.hide()
        self._status = _label("transitStatus")
        self._error = _label("transitError")
        self._error.hide()
        commands = QHBoxLayout()
        commands.addWidget(self._calculate)
        commands.addWidget(self._open_subjects)
        commands.addWidget(self._status, 1)

        self._results = QWidget()
        self._results.setObjectName("transitResults")
        self._natal_summary = _label("natalComparison")
        self._transit_summary = _label("transitComparison")
        legend = _label("sectionLabel", "Inner ring · Natal     Outer ring · Transit")
        self._wheel = QSvgWidget()
        self._wheel.setObjectName("transitWheel")
        self._wheel.setAccessibleName("Natal and transit comparison wheel")
        self._wheel.setMinimumSize(210, 210)
        self._no_aspects = _label("noTransitAspects", "No cross-chart aspects within the current orbs.")
        self._aspects = QTableWidget(0, 4)
        self._aspects.setObjectName("transitAspects")
        self._aspects.setAccessibleName("Cross-chart aspects")
        self._aspects.setHorizontalHeaderLabels(("Transiting point", "Aspect", "Natal point", "Orb"))
        self._aspects.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._aspects.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._aspects.verticalHeader().hide()
        self._aspects.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._aspects.setAlternatingRowColors(True)
        self._aspects.setMinimumWidth(330)

        wheel_panel = QWidget()
        wheel_layout = QVBoxLayout(wheel_panel)
        wheel_layout.setContentsMargins(0, 0, 0, 0)
        wheel_layout.addWidget(legend)
        wheel_layout.addWidget(self._wheel, 1)
        aspects_panel = QWidget()
        aspects_layout = QVBoxLayout(aspects_panel)
        aspects_layout.setContentsMargins(0, 0, 0, 0)
        aspects_layout.addWidget(_label("sectionLabel", "Cross-chart aspects"))
        aspects_layout.addWidget(self._no_aspects)
        aspects_layout.addWidget(self._aspects, 1)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(wheel_panel)
        split.addWidget(aspects_panel)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)

        results_layout = QVBoxLayout(self._results)
        results_layout.setContentsMargins(0, 0, 0, 0)
        results_layout.addWidget(self._natal_summary)
        results_layout.addWidget(self._transit_summary)
        results_layout.addWidget(split, 1)
        self._results.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(form)
        layout.addLayout(commands)
        layout.addWidget(self._error)
        layout.addWidget(self._results, 1)

    def set_subjects(self, subjects: tuple[Subject, ...], selected: str | None) -> None:
        counts = Counter(subject.name.casefold() for subject in subjects)
        labels = [
            f"{subject.name} · {_local_time(subject.birth)} · {subject.birth.location.name}"
            if counts[subject.name.casefold()] > 1 else subject.name
            for subject in subjects
        ]
        collisions = Counter(label.casefold() for label in labels)
        with QSignalBlocker(self._subject):
            self._subject.clear()
            self._subject.addItem("Choose a subject")
            for subject, label in zip(subjects, labels):
                if collisions[label.casefold()] > 1:
                    label = f"{label} · {subject.id[:8]}"
                self._subject.addItem(label, subject.id)
                self._subject.setItemData(self._subject.count() - 1, label, Qt.ItemDataRole.ToolTipRole)
            self._subject.setCurrentIndex(max(self._subject.findData(selected), 0))

    def set_request(self, request: ChartRequest) -> None:
        self._date.setText(_local_time(request))
        self._location.setText(f"{request.location.name} · {request.location.time_zone}")

    def set_state(
        self, *, can_calculate: bool, empty_library: bool, status: str, error: str,
    ) -> None:
        self._calculate.setEnabled(can_calculate)
        self._open_subjects.setVisible(empty_library)
        self._status.setText(status)
        self._error.setText(error)
        self._error.setVisible(bool(error))

    def show_comparison(self, snapshot: TransitSnapshot, subject_name: str) -> None:
        svg = QByteArray(snapshot.wheel_svg)
        renderer = QSvgRenderer(svg)
        if not renderer.isValid() or renderer.viewBoxF().isEmpty():
            raise ValueError("Qt could not load the transit chart SVG.")
        self._wheel.load(svg)
        self._wheel.renderer().setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)

        natal_place = snapshot.natal.location
        transit_place = snapshot.transit.location
        self._natal_summary.setText(
            f"Natal · {subject_name} · {_local_time(snapshot.natal)} · {natal_place.name} · {natal_place.time_zone}"
        )
        self._transit_summary.setText(
            f"Transit · {_local_time(snapshot.transit)} · {transit_place.name} · {transit_place.time_zone}"
        )
        self._aspects.setRowCount(len(snapshot.aspects))
        for row, aspect in enumerate(snapshot.aspects):
            for column, text in enumerate((aspect.transit_point, aspect.aspect, aspect.natal_point, f"{aspect.orb:.2f}°")):
                self._aspects.setItem(row, column, QTableWidgetItem(text))
        self._aspects.scrollToTop()
        self._aspects.setVisible(bool(snapshot.aspects))
        self._no_aspects.setVisible(not snapshot.aspects)
        self._results.show()

    def clear_comparison(self) -> None:
        self._results.hide()
        self._natal_summary.clear()
        self._transit_summary.clear()
        self._aspects.setRowCount(0)
