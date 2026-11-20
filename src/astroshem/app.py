import logging
import sys
from datetime import UTC, datetime

from PyQt6.QtCore import QObject, QSettings, QTimer, pyqtSlot
from PyQt6.QtWidgets import QApplication, QDialog

from .astrology.kerykeion_adapter import calculate_chart
from .astrology.models import ChartRequest, Location
from .settings import load_location, save_location
from .shem.catalog import load_catalog
from .ui.date_time_dialog import DateTimeDialog
from .ui.location_dialog import LocationDialog
from .ui.main_window import MainWindow
from .ui.style import DARK_STYLE


LOGGER = logging.getLogger(__name__)


class ChartController(QObject):
    def __init__(self, window: MainWindow, settings: QSettings) -> None:
        super().__init__(window)
        self._window = window
        self._settings = settings
        self._location = load_location(settings)
        self._last_request: ChartRequest | None = None
        self._selected_instant: datetime | None = None
        window.now_requested.connect(self.refresh)
        window.date_requested.connect(self.edit_date)
        window.location_requested.connect(self.edit_location)

    @pyqtSlot()
    def refresh(self) -> None:
        self._load_chart(self._location)

    @pyqtSlot()
    def edit_date(self) -> None:
        request = self._last_request or ChartRequest(datetime.now(UTC).replace(microsecond=0), self._location)
        dialog = DateTimeDialog(request, self._window)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_instant is not None:
            self._load_chart(self._location, dialog.selected_instant)

    @pyqtSlot()
    def edit_location(self) -> None:
        dialog = LocationDialog(self._location, self._window)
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
        return True


def main() -> int:
    application = QApplication(sys.argv)
    application.setApplicationName("AstroShem")
    application.setOrganizationName("AstroShem")
    application.setStyle("Fusion")
    application.setStyleSheet(DARK_STYLE)

    window = MainWindow(load_catalog())
    controller = ChartController(window, QSettings())
    window.show()
    QTimer.singleShot(0, controller.refresh)
    return application.exec()
