from datetime import datetime
from zoneinfo import ZoneInfo

from PyQt6.QtCore import QDate, QTime, QTimeZone
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QLabel, QTimeEdit, QWidget,
)

from ..astrology.models import ChartRequest, utc_instants_for_local_time


class DateTimeDialog(QDialog):
    def __init__(self, request: ChartRequest, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chart date and time")
        self.setMinimumWidth(375)
        self.selected_instant: datetime | None = None
        self._time_zone = ZoneInfo(request.location.time_zone)
        self._instants = (request.instant_utc,)
        initial_time = request.local_time

        # Keep the editor fields independent of the computer's timezone and DST rules.
        self._date = QDateEdit()
        self._date.setTimeZone(QTimeZone.utc())
        self._date.setDate(QDate(initial_time.year, initial_time.month, initial_time.day))
        self._date.setDisplayFormat("yyyy-MM-dd")
        self._date.setCalendarPopup(True)
        self._date.setKeyboardTracking(False)
        self._time = QTimeEdit()
        self._time.setTimeZone(QTimeZone.utc())
        self._time.setTime(QTime(initial_time.hour, initial_time.minute, initial_time.second))
        self._time.setDisplayFormat("HH:mm:ss")
        self._time.setKeyboardTracking(False)
        self._occurrence = QComboBox()
        self._error = QLabel()
        self._error.setObjectName("errorLabel")
        self._error.setWordWrap(True)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._apply_button = buttons.addButton("Apply", QDialogButtonBox.ButtonRole.AcceptRole)
        self._apply_button.setDefault(True)
        buttons.accepted.connect(self._apply)
        buttons.rejected.connect(self.reject)

        self._form = QFormLayout(self)
        self._form.setContentsMargins(20, 20, 20, 20)
        self._form.setSpacing(12)
        self._form.addRow(QLabel(f"Local time in {request.location.time_zone}"))
        self._form.addRow("&Date", self._date)
        self._form.addRow("&Time", self._time)
        self._form.addRow("Repeated &time", self._occurrence)
        self._form.addRow(self._error)
        self._form.addRow(buttons)

        self._date.dateChanged.connect(self._update_instants)
        self._time.timeChanged.connect(self._update_instants)
        self._update_instants()
        self._date.setFocus()

    def _update_instants(self) -> None:
        index = self._occurrence.currentIndex()
        previous = self._instants[max(index, 0)] if self._instants else None
        local_time = datetime.combine(self._date.date().toPyDate(), self._time.time().toPyTime())
        try:
            self._instants = utc_instants_for_local_time(local_time, self._time_zone)
        except OverflowError:
            self._instants = ()
            message = "This date is outside the supported range."
        else:
            message = (
                "" if self._instants else
                "This local time is skipped when the clocks move forward. Choose another time."
            )

        self._occurrence.clear()
        if len(self._instants) == 2:
            for label, instant in zip(("Earlier", "Later"), self._instants):
                offset = instant.astimezone(self._time_zone).strftime("%:z")
                self._occurrence.addItem(f"{label} occurrence (UTC{offset})")
            if previous in self._instants:
                self._occurrence.setCurrentIndex(self._instants.index(previous))
        self._form.setRowVisible(self._occurrence, len(self._instants) == 2)
        self._error.setText(message)
        self._form.setRowVisible(self._error, bool(message))
        self._apply_button.setEnabled(bool(self._instants))

    def _apply(self) -> None:
        if self._instants:
            self.selected_instant = self._instants[max(self._occurrence.currentIndex(), 0)]
            self.accept()
