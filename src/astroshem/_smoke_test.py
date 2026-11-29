from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtWidgets import QComboBox, QDialogButtonBox, QLabel, QLineEdit, QPushButton, QTableWidget

from .astrology.models import BERLIN
from .places import PlaceRepository
from .shem.catalog import Catalog
from .subjects import SubjectRepository
from .ui.chart_view import ChartView
from .ui.main_window import MainWindow
from .ui.subject_dialog import SubjectDialog


def run(window: MainWindow, catalog: Catalog, subjects: SubjectRepository) -> None:
    location = window.findChild(QLabel, "chartLocation")
    save_button = window.findChild(QPushButton, "saveChart")
    wheel = window.findChild(ChartView)
    if not save_button.isEnabled() or not location.text().startswith(f"{BERLIN.name} (preset)"):
        error = window.findChild(QLabel, "errorLabel")
        raise RuntimeError(f"Berlin first-launch chart was unavailable. Location: {location.text()!r}. {error.text()}")
    if wheel.grab().isNull():
        raise RuntimeError("Qt could not paint the first-launch chart wheel")

    if [angel.number for angel in catalog.search("1")] != [1]:
        raise RuntimeError("Bundled angel catalog did not find angel 1")
    if not any(place.time_zone == "Europe/Paris" for place in PlaceRepository().search("Paris")):
        raise RuntimeError("Bundled city index did not find Paris, France")

    fixture_name = "AstroShem smoke fixture"
    submit_error = None

    def submit_fixture() -> None:
        nonlocal submit_error
        dialog = window.findChild(SubjectDialog)
        if dialog is None:
            return
        try:
            dialog.findChild(QLineEdit, "subjectName").setText(fixture_name)
            buttons = dialog.findChild(QDialogButtonBox)
            save = next(
                button for button in buttons.buttons()
                if buttons.buttonRole(button) == QDialogButtonBox.ButtonRole.AcceptRole
            )
            save.click()
            if dialog.isVisible():
                error = dialog.findChild(QLabel, "errorLabel")
                raise RuntimeError(f"The fixture could not be saved. {error.text()}")
        except Exception as error:
            submit_error = error
            dialog.reject()

    QTimer.singleShot(0, submit_fixture)
    save_button.click()
    if submit_error is not None:
        raise submit_error
    saved = SubjectRepository(subjects.path).list_subjects()
    if len(saved) != 1 or saved[0].name != fixture_name:
        raise RuntimeError("The saved fixture could not be read back from SQLite")

    window.now_requested.emit()
    window.show_subjects()
    window.subjects.view_requested.emit(saved[0].id)
    title = window.findChild(QLabel, "chartTitle")
    if not title.isVisible() or title.text() != f"{fixture_name}’s natal chart":
        raise RuntimeError("The saved fixture chart could not be reopened from Subjects")

    window.findChild(QPushButton, "navigateTransits").click()
    selector = window.transits.findChild(QComboBox, "transitSubject")
    calculate = window.transits.findChild(QPushButton, "calculateTransits")
    if selector.currentData() != saved[0].id or not calculate.isEnabled():
        raise RuntimeError("Transits did not preselect the saved fixture")

    loop = QEventLoop()
    poll = QTimer(loop)
    poll.timeout.connect(lambda: loop.quit() if calculate.isEnabled() else None)
    deadline = QTimer(loop)
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    calculate.click()
    poll.start(25)
    deadline.start(10_000)
    loop.exec()
    poll.stop()
    deadline.stop()
    if not calculate.isEnabled():
        raise RuntimeError("The packaged transit calculation timed out")
    wheel = window.transits.findChild(QSvgWidget, "transitWheel")
    aspects = window.transits.findChild(QTableWidget, "transitAspects")
    if not wheel.isVisible() or not wheel.renderer().isValid() or not aspects.rowCount():
        error = window.transits.findChild(QLabel, "transitError")
        raise RuntimeError(f"The packaged transit comparison was unavailable. {error.text()}")
