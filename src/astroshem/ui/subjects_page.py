from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..subjects import Subject


class SubjectsPage(QWidget):
    view_requested = pyqtSignal(str)
    delete_requested = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self._subjects: dict[str, Subject] = {}
        self._search = QLineEdit()
        self._search.setObjectName("subjectSearch")
        self._search.setAccessibleName("Search subjects by name")
        self._search.setPlaceholderText("Search by name")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(lambda: self._update_rows())

        self._view = QPushButton("View chart")
        self._view.setObjectName("viewSubject")
        self._view.clicked.connect(self._open_selection)
        self._view.setEnabled(False)
        controls = QHBoxLayout()
        controls.addWidget(self._search, 1)
        controls.addWidget(self._view)

        self._error = QLabel()
        self._error.setObjectName("subjectLibraryError")
        self._error.setTextFormat(Qt.TextFormat.PlainText)
        self._error.setWordWrap(True)
        self._error.hide()
        self._empty = QLabel()
        self._empty.setObjectName("mutedLabel")

        self._table = QTableWidget(0, 6)
        self._table.setObjectName("subjectsTable")
        self._table.setAccessibleName("Saved subjects")
        self._table.setHorizontalHeaderLabels(["Name", "Birth date/time", "Timezone", "Notes", "Tags", "Actions"])
        self._table.verticalHeader().hide()
        self._table.verticalHeader().setDefaultSectionSize(28)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setTabKeyNavigation(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self._table.itemSelectionChanged.connect(self._update_action)
        self._table.doubleClicked.connect(self._open_selection)
        keyboard_open = QShortcut(self._table)
        keyboard_open.setKeys([QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)])
        keyboard_open.setContext(Qt.ShortcutContext.WidgetShortcut)
        keyboard_open.activated.connect(self._open_selection)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addLayout(controls)
        layout.addWidget(self._error)
        layout.addWidget(self._empty)
        layout.addWidget(self._table, 1)
        self._update_rows()

    def set_subjects(self, subjects: tuple[Subject, ...]) -> None:
        self._subjects = {subject.id: subject for subject in subjects}
        self._error.hide()
        self._update_rows()

    def upsert_subject(self, subject: Subject) -> None:
        self._subjects[subject.id] = subject
        self._update_rows(subject.id)

    def remove_subject(self, subject_id: str) -> None:
        self._subjects.pop(subject_id, None)
        self._error.hide()
        self._update_rows()
        self._table.setFocus()

    def show_error(self, message: str) -> None:
        self._error.setText(message)
        self._error.show()
        self._empty.hide()

    def _selected_id(self) -> str | None:
        rows = self._table.selectionModel().selectedRows(0)
        return rows[0].data(Qt.ItemDataRole.UserRole) if rows else None

    def _update_rows(self, preferred_id: str | None = None) -> None:
        selected = preferred_id or self._selected_id()
        query = self._search.text().strip().casefold()
        matches = sorted(
            (subject for subject in self._subjects.values() if query in subject.name.casefold()),
            key=lambda subject: (subject.name.casefold(), subject.birth.instant_utc, subject.id),
        )
        with QSignalBlocker(self._table):
            self._table.clearSelection()
            self._table.clearContents()
            self._table.setRowCount(len(matches))
            for index, subject in enumerate(matches):
                local_time = subject.birth.local_time
                values = (
                    subject.name, local_time.replace(tzinfo=None).isoformat(sep=" ", timespec="seconds"),
                    subject.birth.location.time_zone, "", "",
                )
                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    self._table.setItem(index, column, item)
                self._table.item(index, 0).setData(Qt.ItemDataRole.UserRole, subject.id)
                delete = QPushButton("Delete")
                delete.setObjectName("deleteSubject")
                delete.setAutoDefault(True)
                delete.setAccessibleName(f"Delete subject {subject.name}, {values[1]}, {values[2]}")
                delete.clicked.connect(lambda checked=False, subject=subject: self._confirm_delete(subject))
                # Keep button focus separate from the table's current row.
                actions = QWidget()
                action_layout = QHBoxLayout(actions)
                action_layout.setContentsMargins(4, 0, 4, 0)
                action_layout.addWidget(delete)
                self._table.setCellWidget(index, 5, actions)
                if subject.id == selected:
                    self._table.selectRow(index)
        self._empty.setText(
            "No subjects match your search." if self._subjects else "No saved subjects yet."
        )
        self._empty.setVisible(not matches and self._error.isHidden())
        self._update_action()

    def _update_action(self) -> None:
        self._view.setEnabled(self._selected_id() is not None)

    def _open_selection(self) -> None:
        subject_id = self._selected_id()
        if subject_id is not None:
            self.view_requested.emit(subject_id)

    def _confirm_delete(self, subject: Subject) -> None:
        birth = subject.birth
        local_time = birth.local_time
        confirmation = QMessageBox(self)
        confirmation.setWindowTitle("Delete subject?")
        confirmation.setIcon(QMessageBox.Icon.Warning)
        confirmation.setTextFormat(Qt.TextFormat.PlainText)
        confirmation.setText(
            f"Delete {subject.name} from Subjects?\n\n"
            f"{local_time:%Y-%m-%d %H:%M:%S} (UTC{local_time:%:z})\n"
            f"{birth.location.time_zone}\n{birth.location.name}"
        )
        confirmation.setInformativeText("This permanently deletes the saved subject.")
        cancel = confirmation.addButton(QMessageBox.StandardButton.Cancel)
        delete = confirmation.addButton("Delete subject", QMessageBox.ButtonRole.DestructiveRole)
        confirmation.setDefaultButton(cancel)
        confirmation.setEscapeButton(cancel)
        confirmation.exec()
        confirmed = confirmation.clickedButton() is delete
        confirmation.deleteLater()
        if confirmed:
            self.delete_requested.emit(subject.id)
