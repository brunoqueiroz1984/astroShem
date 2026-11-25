from PyQt6.QtCore import QEvent, QModelIndex, QObject, QStringListModel, Qt
from PyQt6.QtWidgets import QCompleter, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ..subjects import tag_key, validate_tag


class TagEditor(QWidget):
    def __init__(self, tags: tuple[str, ...], saved_tags: tuple[str, ...]) -> None:
        super().__init__()
        self._saved = {tag_key(tag): tag for tag in (*tags, *saved_tags)}
        self._attached: dict[str, str] = {}

        self._input = QLineEdit()
        self._input.setObjectName("subjectTagInput")
        self._input.setAccessibleName("Add a subject tag")
        self._input.setPlaceholderText("Type a tag, then press Space or Enter")
        self.setFocusProxy(self._input)

        self._results = QStringListModel(self)
        self._completer = QCompleter(self._results, self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self._completer.setMaxVisibleItems(8)
        self._popup = self._completer.popup()
        self._popup.setAccessibleName("Matching tags")
        self._input.setCompleter(self._completer)
        self._completer.activated[str].connect(self._add_tag)
        self._input.installEventFilter(self)
        self._popup.installEventFilter(self)
        self._input.textEdited.connect(self._show_matches)

        self._error = QLabel()
        self._error.setObjectName("errorLabel")
        self._error.setWordWrap(True)
        self._error.hide()

        chips = QWidget()
        self._chips = QHBoxLayout(chips)
        self._chips.setContentsMargins(0, 0, 0, 0)
        self._chips.setSpacing(6)
        self._chips.addStretch()
        self._strip = QScrollArea()
        self._strip.setWidgetResizable(True)
        self._strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._strip.setFrameShape(QScrollArea.Shape.NoFrame)
        self._strip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._strip.setWidget(chips)
        self._strip.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._strip)
        layout.addWidget(self._input)
        layout.addWidget(self._error)
        for tag in tags:
            self._attach(tag)

    @property
    def tags(self) -> tuple[str, ...]:
        return tuple(self._attached.values())

    def commit_pending(self) -> bool:
        return self._add_tag(self._input.text())

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
                text = self._input.text()
                if key != Qt.Key.Key_Space and self._popup.isVisible():
                    index = self._popup.currentIndex()
                    if index.isValid():
                        text = index.data()
                self._add_tag(text)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def _show_matches(self, text: str) -> None:
        self._error.hide()
        self._popup.hide()
        query = tag_key(text)
        if not query:
            return
        keys = sorted(
            (key for key in self._saved if query in key and key not in self._attached),
            key=lambda key: (not key.startswith(query), key),
        )
        if keys:
            self._results.setStringList([self._saved[key] for key in keys])
            self._completer.complete()
            self._popup.setCurrentIndex(QModelIndex())

    def _add_tag(self, text: str) -> bool:
        self._popup.hide()
        if not text.strip():
            return True
        try:
            tag = validate_tag(text)
        except ValueError as error:
            self._error.setText(str(error))
            self._error.show()
            self._input.setFocus()
            return False
        key = tag_key(tag)
        if key not in self._attached:
            self._attach(self._saved.get(key, tag))
        self._input.clear()
        self._error.hide()
        return True

    def _attach(self, tag: str) -> None:
        key = tag_key(tag)
        self._attached[key] = tag
        chip = QPushButton(f"{tag}  ×")
        chip.setObjectName("subjectTagChip")
        chip.setAccessibleName(f"Remove tag {tag}")
        chip.setAutoDefault(False)
        chip.clicked.connect(lambda: self._remove(key, chip))
        self._chips.insertWidget(self._chips.count() - 1, chip)
        self._strip.setFixedHeight(chip.sizeHint().height() + self._strip.horizontalScrollBar().sizeHint().height())
        self._strip.show()

    def _remove(self, key: str, chip: QPushButton) -> None:
        del self._attached[key]
        self._input.setFocus()
        self._chips.removeWidget(chip)
        chip.hide()
        chip.deleteLater()
        self._strip.setVisible(bool(self._attached))
        self._show_matches(self._input.text())
