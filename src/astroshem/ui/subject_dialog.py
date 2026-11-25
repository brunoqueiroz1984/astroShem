from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QWidget

from ..astrology.models import ChartRequest
from .date_time_dialog import DateTimeFields
from .location_dialog import LocationFields
from .tag_editor import TagEditor


class SubjectDialog(QDialog):
    submitted = pyqtSignal(str, object, str, object)

    def __init__(
        self, request: ChartRequest, parent: QWidget, *, name: str | None = None,
        notes: str = "", tags: tuple[str, ...] = (), saved_tags: tuple[str, ...] = (),
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Save natal chart" if name is None else "Edit natal chart")
        self.setMinimumWidth(425)
        self._name = QLineEdit(name or "")
        self._name.setObjectName("subjectName")
        self._notes = QPlainTextEdit(notes)
        self._notes.setObjectName("subjectNotes")
        self._notes.setAccessibleName("Subject notes")
        self._notes.setTabChangesFocus(True)
        self._notes.setFixedHeight(90)
        self._tags = TagEditor(tags, saved_tags)
        self._original_request = request if name is not None else None
        self._original_notes = notes
        self._initial_notes_text = self._notes.toPlainText()
        self._error = QLabel()
        self._error.setObjectName("errorLabel")
        self._error.setTextFormat(Qt.TextFormat.PlainText)
        self._error.setWordWrap(True)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._save = buttons.addButton(
            "Save chart" if name is None else "Save changes",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        self._save.setDefault(True)
        buttons.accepted.connect(self._submit)
        buttons.rejected.connect(self.reject)

        form = QFormLayout(self)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)
        form.addRow("Subject &name", self._name)
        self._time = DateTimeFields(request, form, date_label="Birth &date", time_label="Birth &time")
        self._location = LocationFields(request.location, form, name_label="Birth&place")
        self._initial_birth_fields = (self._time.selected_instant, self._location.location())
        form.addRow("N&otes", self._notes)
        form.addRow("Ta&gs", self._tags)
        form.addRow(self._error)
        form.addRow(buttons)

        self._location.time_zone.textChanged.connect(self._time.set_time_zone)
        self._time.changed.connect(self._sync_validation)
        self._name.textChanged.connect(self._sync_validation)
        self._sync_validation()
        self._name.setFocus()
        self._name.selectAll()

    def show_error(self, message: str) -> None:
        self._error.setText(message)
        self._error.setVisible(bool(message))

    def _sync_validation(self) -> None:
        self.show_error(self._time.error_message)
        self._save.setEnabled(bool(self._name.text().strip()) and self._time.selected_instant is not None)

    def _submit(self) -> None:
        name = self._name.text().strip()
        instant = self._time.selected_instant
        if not name or instant is None:
            return
        try:
            location = self._location.location()
            request = ChartRequest(instant, location)
        except ValueError as error:
            self.show_error(str(error))
            return
        if not self._tags.commit_pending():
            return
        if self._original_request is not None and (instant, location) == self._initial_birth_fields:
            request = self._original_request
        notes = self._notes.toPlainText()
        if notes == self._initial_notes_text:
            notes = self._original_notes
        self.submitted.emit(name, request, notes, self._tags.tags)
