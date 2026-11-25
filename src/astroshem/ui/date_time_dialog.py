from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PyQt6.QtCore import QDate, QObject, QTime, QTimeZone, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QLabel, QTimeEdit, QWidget,
)

from ..astrology.models import ChartRequest, utc_instants_for_local_time


class DateTimeFields(QObject):
    changed = pyqtSignal()

    def __init__(
        self, request: ChartRequest, form: QFormLayout, *, date_label: str = "&Date", time_label: str = "&Time",
    ) -> None:
        super().__init__(form)
        self._form = form
        self._time_zone = request.location.time_zone
        self._initial_instant = request.instant_utc
        self._instants: tuple[datetime, ...] = ()
        self.error_message = ""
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
        form.addRow(date_label, self._date)
        form.addRow(time_label, self._time)
        form.addRow("Repeated time &offset", self._occurrence)
        self._date.dateChanged.connect(self._update_instants)
        self._time.timeChanged.connect(self._update_instants)
        self._update_instants()

    @property
    def selected_instant(self) -> datetime | None:
        if self._instants:
            return self._instants[max(self._occurrence.currentIndex(), 0)]
        return None

    def focus_date(self) -> None:
        self._date.setFocus()

    def set_time_zone(self, time_zone: str) -> None:
        self._time_zone = time_zone.strip()
        self._update_instants()

    def _update_instants(self) -> None:
        previous = self.selected_instant or self._initial_instant
        local_time = datetime.combine(self._date.date().toPyDate(), self._time.time().toPyTime())
        self._instants = ()
        self._occurrence.clear()
        try:
            zone = ZoneInfo(self._time_zone)
            self._instants = utc_instants_for_local_time(local_time, zone)
        except (ValueError, ZoneInfoNotFoundError):
            self.error_message = "Enter an IANA time zone such as Europe/Berlin."
        except OverflowError:
            self.error_message = "This date is outside the supported range."
        else:
            self.error_message = (
                "" if self._instants else
                "This local time is skipped when the clocks move forward. Choose another time."
            )
            if len(self._instants) == 2:
                for label, instant in zip(("Earlier", "Later"), self._instants):
                    offset = instant.astimezone(zone).strftime("%:z")
                    self._occurrence.addItem(f"{label} occurrence (UTC{offset})")
                displayed_previous = previous.replace(microsecond=0)
                if displayed_previous in self._instants:
                    self._occurrence.setCurrentIndex(self._instants.index(displayed_previous))
        self._form.setRowVisible(self._occurrence, len(self._instants) == 2)
        self.changed.emit()


class DateTimeDialog(QDialog):
    def __init__(self, request: ChartRequest, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chart date and time")
        self.setMinimumWidth(375)
        self.selected_instant: datetime | None = None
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
        self._fields = DateTimeFields(request, self._form)
        self._form.addRow(self._error)
        self._form.addRow(buttons)

        self._fields.changed.connect(self._sync_validation)
        self._sync_validation()
        self._fields.focus_date()

    def _sync_validation(self) -> None:
        message = self._fields.error_message
        self._error.setText(message)
        self._form.setRowVisible(self._error, bool(message))
        self._apply_button.setEnabled(not message)

    def _apply(self) -> None:
        self.selected_instant = self._fields.selected_instant
        if self.selected_instant is not None:
            self.accept()
