import logging
import sys
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from PyQt6.QtCore import QObject, QSettings, QStandardPaths, QTimer, pyqtSlot
from PyQt6.QtWidgets import QApplication, QDialog

from .astrology.kerykeion_adapter import calculate_chart
from .astrology.models import ChartRequest, Location
from .settings import load_location, save_location
from .shem.catalog import load_catalog
from .subjects import Subject, SubjectRepository, SubjectStoreError
from .transit_controller import TransitController
from .ui.date_time_dialog import DateTimeDialog
from .ui.location_dialog import LocationDialog
from .ui.main_window import MainWindow, PreparedChart
from .ui.style import DARK_STYLE
from .ui.subject_dialog import SubjectDialog


LOGGER = logging.getLogger(__name__)


class ChartController(QObject):
    def __init__(self, window: MainWindow, settings: QSettings, subjects: SubjectRepository) -> None:
        super().__init__(window)
        self._window = window
        self._settings = settings
        self._subjects = subjects
        self._location = load_location(settings)
        self._last_request: ChartRequest | None = None
        self._selected_instant: datetime | None = None
        self._active_subject: Subject | None = None
        self._transits = TransitController(window.transits, subjects)
        window.now_requested.connect(self.refresh)
        window.date_requested.connect(self.edit_date)
        window.location_requested.connect(self.edit_location)
        window.save_chart_requested.connect(self.edit_subject)
        window.subjects_requested.connect(self.load_subjects)
        window.transits_requested.connect(self.open_transits)
        window.subjects.view_requested.connect(self.open_subject)
        window.subjects.delete_requested.connect(self.delete_subject)

    @pyqtSlot()
    def refresh(self) -> None:
        self._load_chart(self._location)

    @pyqtSlot()
    def edit_date(self) -> None:
        request = self._last_request or ChartRequest(datetime.now(UTC).replace(microsecond=0), self._location)
        dialog = DateTimeDialog(request, self._window)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_instant is not None:
            self._load_chart(request.location, dialog.selected_instant)

    @pyqtSlot()
    def edit_location(self) -> None:
        location = self._last_request.location if self._last_request is not None else self._location
        dialog = LocationDialog(location, self._window)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_location is not None:
            self.apply_location(dialog.selected_location)

    def apply_location(self, location: Location) -> None:
        if self._load_chart(location, self._selected_instant):
            self._location = location
            try:
                save_location(self._settings, location)
            except OSError as error:
                self._window.show_error(str(error))

    def _load_chart(self, location: Location, selected_instant: datetime | None = None) -> bool:
        instant = selected_instant if selected_instant is not None else datetime.now(UTC).replace(microsecond=0)
        request = ChartRequest(instant, location)
        try:
            self._window.set_chart(calculate_chart(request), is_current=selected_instant is None)
        except Exception as error:
            LOGGER.exception("Chart calculation or rendering failed")
            self._window.show_error(f"Unable to calculate the chart for {location.name}. {error}")
            return False
        self._last_request = request
        self._selected_instant = selected_instant
        self._active_subject = None
        return True

    @pyqtSlot()
    def load_subjects(self) -> None:
        try:
            subjects = self._subjects.list_subjects()
        except SubjectStoreError as error:
            self._window.subjects.show_error(str(error))
            return
        self._window.subjects.set_subjects(subjects)

    @pyqtSlot()
    def open_transits(self) -> None:
        active_id = self._active_subject.id if self._active_subject is not None else None
        self._transits.open(self._location, active_id)

    @pyqtSlot()
    def shutdown(self) -> None:
        self._transits.shutdown()

    @pyqtSlot(str)
    def open_subject(self, subject_id: str) -> None:
        try:
            subject = self._subjects.get(subject_id)
            prepared = self._window.prepare_chart(calculate_chart(subject.birth))
        except SubjectStoreError as error:
            self._window.subjects.show_error(str(error))
            return
        except Exception as error:
            LOGGER.exception("Saved chart could not be calculated or rendered")
            self._window.subjects.show_error(f"Unable to open the natal chart. {error}")
            return
        self._show_subject(subject, prepared)

    @pyqtSlot(str)
    def delete_subject(self, subject_id: str) -> None:
        try:
            self._subjects.delete(subject_id)
        except SubjectStoreError as error:
            self._window.subjects.show_error(str(error))
            return

        self._window.subjects.remove_subject(subject_id)
        self._transits.subject_deleted(subject_id)
        subject = self._active_subject
        if subject is not None and subject.id == subject_id:
            self._active_subject = None
            self._selected_instant = subject.birth.instant_utc
            self._window.detach_subject_chart()

    @pyqtSlot()
    def edit_subject(self) -> None:
        if self._last_request is None:
            return
        subject = self._active_subject
        catalog_error = ""
        try:
            saved_tags = self._subjects.list_tags()
        except SubjectStoreError as error:
            saved_tags = ()
            catalog_error = str(error)
        dialog = SubjectDialog(
            self._last_request, self._window,
            name=subject.name if subject else None,
            notes=subject.notes if subject else "", tags=subject.tags if subject else (), saved_tags=saved_tags,
        )
        if catalog_error:
            dialog.show_error(catalog_error)
        dialog.submitted.connect(partial(self._save_subject, dialog, subject))
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _save_subject(
        self, dialog: SubjectDialog, subject: Subject | None, name: str, request: ChartRequest,
        notes: str, tags: tuple[str, ...],
    ) -> None:
        prepared = None
        if subject is None or request != subject.birth:
            try:
                prepared = self._window.prepare_chart(calculate_chart(request))
            except Exception as error:
                LOGGER.exception("Natal chart could not be calculated or rendered")
                dialog.show_error(f"Unable to calculate the natal chart. {error}")
                return
        try:
            if subject is None:
                saved = self._subjects.create(name, request, notes=notes, tags=tags)
            elif prepared is None:
                saved = self._subjects.update(subject.id, name, notes=notes, tags=tags, expected_birth=request)
            else:
                saved = self._subjects.update(subject.id, name, request, notes=notes, tags=tags)
        except SubjectStoreError as error:
            dialog.show_error(str(error))
            return
        self._window.subjects.upsert_subject(saved)
        self._transits.subject_saved(saved)
        self._show_subject(saved, prepared)
        dialog.accept()

    def _show_subject(self, subject: Subject, prepared: PreparedChart | None) -> None:
        if prepared is None:
            self._window.update_subject_title(subject.name)
        else:
            self._window.display_chart(prepared, subject_name=subject.name)
        self._active_subject = subject
        self._last_request = subject.birth
        self._selected_instant = None
        self._window.show_home()


def main(*, smoke_directory: Path | None = None) -> int:
    application = QApplication(sys.argv if smoke_directory is None else sys.argv[:1])
    application.setApplicationName("AstroShem")
    application.setOrganizationName("AstroShem")
    application.setStyle("Fusion")
    application.setStyleSheet(DARK_STYLE)

    if smoke_directory is None:
        data_directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
        settings = QSettings()
    else:
        data_directory = smoke_directory
        settings = QSettings(str(data_directory / "settings.ini"), QSettings.Format.IniFormat)
    subjects = SubjectRepository(data_directory / "subjects.sqlite3")
    catalog = load_catalog()
    window = MainWindow(catalog, settings=settings)
    controller = ChartController(window, settings, subjects)
    application.aboutToQuit.connect(controller.shutdown)
    window.show()
    if smoke_directory is None:
        QTimer.singleShot(0, controller.refresh)
    else:
        from ._smoke_test import run

        def check_package() -> None:
            try:
                controller.refresh()
                run(window, catalog, subjects)
            except Exception:
                LOGGER.exception("Packaged smoke test failed")
                application.exit(1)
            else:
                LOGGER.info("Packaged smoke test passed")
                application.exit(0)

        QTimer.singleShot(0, check_package)
    return application.exec()
