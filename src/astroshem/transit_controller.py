from dataclasses import dataclass
from datetime import UTC, datetime

from PyQt6.QtCore import QObject, QRunnable, Qt, QThreadPool, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QDialog

from .astrology.kerykeion_adapter import calculate_transit
from .astrology.models import ChartRequest, Location, TransitSnapshot
from .subjects import Subject, SubjectRepository, SubjectStoreError
from .ui.date_time_dialog import DateTimeDialog
from .ui.location_dialog import LocationDialog
from .ui.transits_page import TransitsPage


@dataclass(frozen=True, slots=True)
class _Comparison:
    subject_id: str
    natal: ChartRequest
    transit: ChartRequest


class _TransitSignals(QObject):
    finished = pyqtSignal(int, object, object, str)


class _TransitJob(QRunnable):
    def __init__(self, generation: int, comparison: _Comparison) -> None:
        super().__init__()
        self.generation = generation
        self.comparison = comparison
        self.signals = _TransitSignals()

    def run(self) -> None:
        try:
            result = calculate_transit(self.comparison.natal, self.comparison.transit)
        except Exception as error:
            self.signals.finished.emit(self.generation, self.comparison, None, f"Unable to calculate transits. {error}")
        else:
            self.signals.finished.emit(self.generation, self.comparison, result, "")


class TransitController(QObject):
    def __init__(self, page: TransitsPage, repository: SubjectRepository) -> None:
        super().__init__(page)
        self._page = page
        self._repository = repository
        self._subjects: dict[str, Subject] = {}
        self._library_loaded = False
        self._library_error = ""
        self._selected: str | None = None
        self._transit: ChartRequest | None = None
        self._displayed: _Comparison | None = None
        self._error = ""
        self._generation = 0
        self._calculating = False
        self._running = False
        self._pending: tuple[int, _Comparison] | None = None
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        page.subject_changed.connect(self._select_subject)
        page.date_requested.connect(self._edit_date)
        page.location_requested.connect(self._edit_location)
        page.calculate_requested.connect(self._calculate)

    def open(self, remembered_location: Location, preferred_subject: str | None) -> None:
        if self._transit is None:
            self._transit = ChartRequest(datetime.now(UTC).replace(microsecond=0), remembered_location)
            self._page.set_request(self._transit)
        try:
            subjects = self._repository.list_subjects()
        except SubjectStoreError as error:
            self._library_error = str(error)
            self._discard_request()
            self._sync_page()
            return

        preferred = preferred_subject if not self._library_loaded else None
        self._library_loaded = True
        self._library_error = ""
        self._set_subjects({subject.id: subject for subject in subjects}, preferred)

    def subject_saved(self, subject: Subject) -> None:
        if self._library_loaded:
            self._set_subjects({**self._subjects, subject.id: subject})

    def subject_deleted(self, subject_id: str) -> None:
        if subject_id in self._subjects:
            self._set_subjects({key: subject for key, subject in self._subjects.items() if key != subject_id})

    def shutdown(self) -> None:
        self._discard_request()
        self._pool.waitForDone()

    def _set_subjects(self, subjects: dict[str, Subject], preferred: str | None = None) -> None:
        previous = self._comparison()
        self._subjects = subjects
        selected = self._selected or preferred
        self._selected = selected if selected in subjects else None
        self._page.set_subjects(tuple(subjects.values()), self._selected)
        if self._comparison() != previous:
            self._discard_request()
        if self._displayed is not None and self._displayed.subject_id not in subjects:
            self._displayed = None
            self._page.clear_comparison()
        self._sync_page()

    def _comparison(self) -> _Comparison | None:
        if self._selected is not None and self._transit is not None:
            return _Comparison(self._selected, self._subjects[self._selected].birth, self._transit)
        return None

    @pyqtSlot(object)
    def _select_subject(self, subject_id: str | None) -> None:
        if subject_id != self._selected:
            self._selected = subject_id
            self._discard_request()
            self._sync_page()

    @pyqtSlot()
    def _edit_date(self) -> None:
        request = self._transit
        if request is None:
            return
        dialog = DateTimeDialog(request, self._page)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_instant is not None:
                self._change_transit(ChartRequest(dialog.selected_instant, request.location))
        finally:
            dialog.deleteLater()

    @pyqtSlot()
    def _edit_location(self) -> None:
        request = self._transit
        if request is None:
            return
        dialog = LocationDialog(request.location, self._page)
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_location is not None:
                self._change_transit(ChartRequest(request.instant_utc, dialog.selected_location))
        finally:
            dialog.deleteLater()

    def _change_transit(self, request: ChartRequest) -> None:
        if request != self._transit:
            self._transit = request
            self._page.set_request(request)
            self._discard_request()
            self._sync_page()

    def _discard_request(self) -> None:
        self._generation += 1
        self._pending = None
        self._calculating = False
        self._error = ""

    @pyqtSlot()
    def _calculate(self) -> None:
        comparison = self._comparison()
        if comparison is None or self._calculating or self._library_error:
            return
        self._generation += 1
        self._pending = (self._generation, comparison)
        self._calculating = True
        self._error = ""
        self._sync_page()
        self._start_pending()

    def _start_pending(self) -> None:
        if self._running or self._pending is None:
            return
        job = _TransitJob(*self._pending)
        self._pending = None
        self._running = True
        job.signals.finished.connect(self._finish, Qt.ConnectionType.QueuedConnection)
        self._pool.start(job)

    @pyqtSlot(int, object, object, str)
    def _finish(
        self, generation: int, comparison: _Comparison, result: TransitSnapshot | None, error: str,
    ) -> None:
        self._running = False
        if generation == self._generation:
            self._calculating = False
            if result is not None:
                try:
                    self._page.show_comparison(result, self._subjects[comparison.subject_id].name)
                except ValueError as render_error:
                    error = str(render_error)
                else:
                    self._displayed = comparison
            self._error = error
            self._sync_page()
        self._start_pending()

    def _sync_page(self) -> None:
        comparison = self._comparison()
        empty_library = self._library_loaded and not self._library_error and not self._subjects
        status = ""
        if self._calculating:
            status = "Calculating transits…"
        elif empty_library:
            status = "No saved natal charts."
        if self._displayed is not None and (self._calculating or self._displayed != comparison or self._error):
            status = f"{status} Showing previous comparison.".strip()
        self._page.set_state(
            can_calculate=comparison is not None and not self._calculating and not self._library_error,
            empty_library=empty_library,
            status=status,
            error=self._library_error or self._error,
        )
