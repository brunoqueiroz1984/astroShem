from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtGui import QActionGroup, QKeySequence, QResizeEvent, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMenu,
    QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QToolButton,
    QVBoxLayout, QWidget,
)

from ..subjects import Subject, tag_key


class _MetadataPreview(QWidget):
    def __init__(self, subject: Subject, section: str) -> None:
        super().__init__()
        self.setObjectName("subjectMetadataPreview")
        self._section = section
        self._subject_name = subject.name
        self._tags = subject.tags if section == "Tags" else ()
        self._full_text = "\n".join(self._tags) if self._tags else subject.notes
        if self._tags:
            self._one_line = ", ".join(self._tags)
            self._has_more_lines = False
        else:
            lines = self._full_text.splitlines()
            self._one_line = lines[0] if lines else ""
            self._has_more_lines = self._full_text != self._one_line

        self._label = QLabel()
        self._label.setTextFormat(Qt.TextFormat.PlainText)
        self._label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._more = QToolButton()
        self._more.setObjectName("showSubjectMetadata")
        self._more.setText("…")
        self._more.setAccessibleName(
            f"Show all {section.lower()} for {subject.name}, {subject.birth.local_time:%Y-%m-%d %H:%M:%S}"
        )
        self._more.setToolTip(f"Show all {section.lower()}")
        self._more.setFixedSize(26, 24)
        self._more.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._more.clicked.connect(self._open_full_text)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 0, 4, 0)
        layout.setSpacing(4)
        layout.addWidget(self._label, 1)
        layout.addWidget(self._more)
        self._update_preview()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_preview()

    def _update_preview(self) -> None:
        layout = self.layout()
        margins = layout.contentsMargins()
        width = self.width() - margins.left() - margins.right()
        metrics = self._label.fontMetrics()
        overflowing = self._has_more_lines or metrics.horizontalAdvance(self._one_line) > width
        self._more.setVisible(overflowing)
        if not overflowing:
            self._label.setText(self._one_line)
            return
        width = max(0, width - self._more.width() - layout.spacing())
        if self._tags:
            visible: list[str] = []
            for tag in self._tags:
                if metrics.horizontalAdvance(", ".join([*visible, tag])) <= width:
                    visible.append(tag)
            self._label.setText(", ".join(visible))
        else:
            self._label.setText(metrics.elidedText(self._one_line, Qt.TextElideMode.ElideRight, width))

    def _open_full_text(self) -> None:
        dialog = QDialog(self.window())
        dialog.setWindowTitle(f"{self._section} for {self._subject_name}")
        dialog.resize(460, 320)
        text = QPlainTextEdit(self._full_text)
        text.setAccessibleName(f"Full {self._section.lower()}")
        text.setReadOnly(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.reject)
        layout = QVBoxLayout(dialog)
        layout.addWidget(text)
        layout.addWidget(buttons)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
            self.window().activateWindow()
            self._more.setFocus(Qt.FocusReason.PopupFocusReason)


class SubjectsPage(QWidget):
    view_requested = pyqtSignal(str)
    delete_requested = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self._subjects: dict[str, Subject] = {}
        self._search_tags = False
        self._search = QLineEdit()
        self._search.setObjectName("subjectSearch")
        self._search.setAccessibleName("Search subjects by name")
        self._search.setPlaceholderText("Search by name")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(lambda: self._update_rows())

        filter_button = QPushButton("Filter")
        filter_button.setObjectName("subjectFilter")
        filter_menu = QMenu(filter_button)
        modes = QActionGroup(filter_menu)
        for title, search_tags in (("Name", False), ("Tag", True)):
            action = filter_menu.addAction(title)
            action.setCheckable(True)
            action.setChecked(not search_tags)
            modes.addAction(action)
            action.triggered.connect(lambda checked=False, search_tags=search_tags: self._set_search_mode(search_tags))
        filter_button.setMenu(filter_menu)

        self._view = QPushButton("View chart")
        self._view.setObjectName("viewSubject")
        self._view.clicked.connect(self._open_selection)
        self._view.setEnabled(False)
        controls = QHBoxLayout()
        controls.addWidget(self._search, 1)
        controls.addWidget(filter_button)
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

    def _set_search_mode(self, search_tags: bool) -> None:
        if search_tags == self._search_tags:
            return
        self._search_tags = search_tags
        field = "tag" if search_tags else "name"
        self._search.setPlaceholderText(f"Search by {field}")
        self._search.setAccessibleName(f"Search subjects by {field}")
        with QSignalBlocker(self._search):
            self._search.clear()
        self._update_rows()
        self._search.setFocus()

    def _update_rows(self, preferred_id: str | None = None) -> None:
        selected = preferred_id or self._selected_id()
        if self._search_tags:
            query = tag_key(self._search.text())
            subjects = (
                subject for subject in self._subjects.values()
                if not query or any(query in tag_key(tag) for tag in subject.tags)
            )
        else:
            query = self._search.text().strip().casefold()
            subjects = (subject for subject in self._subjects.values() if query in subject.name.casefold())
        matches = sorted(
            subjects,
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
                if subject.notes:
                    self._table.setCellWidget(index, 3, _MetadataPreview(subject, "Notes"))
                if subject.tags:
                    self._table.setCellWidget(index, 4, _MetadataPreview(subject, "Tags"))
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
