import sqlite3

from PyQt6.QtCore import QEvent, QModelIndex, QObject, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import QCompleter, QLabel, QLineEdit, QVBoxLayout, QWidget

from ..places import PlaceRepository, place_search_key


class CitySearch(QWidget):
    place_selected = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self._places = PlaceRepository()
        self._input = QLineEdit()
        self._input.setObjectName("citySearch")
        self._input.setAccessibleName("Search cities")
        self._input.setPlaceholderText("Type a city name")
        self._input.setClearButtonEnabled(True)
        self.setFocusProxy(self._input)

        self._status = QLabel()
        self._status.setObjectName("mutedLabel")
        self._status.setWordWrap(True)
        self._status.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._input)
        layout.addWidget(self._status)

        self._results = QStandardItemModel(self)
        self._completer = QCompleter(self._results, self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self._completer.setMaxVisibleItems(8)
        self._completer.popup().setAccessibleName("City search results")
        self._completer.activated[QModelIndex].connect(self._select_place)
        self._input.setCompleter(self._completer)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(125)
        self._timer.timeout.connect(self._show_matches)
        self._input.textEdited.connect(self._queue_search)
        self._input.installEventFilter(self)
        self._completer.popup().installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # Enter in the city field selects a place without submitting its containing dialog.
            if self._timer.isActive():
                self._timer.stop()
                self._show_matches()
            popup = self._completer.popup()
            if popup.isVisible():
                index = popup.currentIndex()
                if not index.isValid():
                    index = popup.model().index(0, 0)
                self._select_place(index)
                popup.hide()
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def _queue_search(self, text: str) -> None:
        self._timer.stop()
        self._completer.popup().hide()
        self._results.clear()
        self._status.hide()
        if len(place_search_key(text)) >= 2:
            self._timer.start()

    def _show_matches(self) -> None:
        if not self._input.hasFocus():
            return
        try:
            places = self._places.search(self._input.text())
        except sqlite3.Error:
            self._set_status("City search is unavailable. Enter the location manually.")
            return
        if not places:
            self._set_status("No matching cities. Enter the location manually.")
            return
        for place in places:
            item = QStandardItem(place.label)
            item.setData(place, Qt.ItemDataRole.UserRole)
            item.setToolTip(f"{place.label}\n{place.latitude:.5f}°, {place.longitude:.5f}° · {place.time_zone}")
            self._results.appendRow(item)
        self._completer.complete()

    def _set_status(self, message: str) -> None:
        self._status.setText(message)
        self._status.show()

    def _select_place(self, index: QModelIndex) -> None:
        self._timer.stop()
        self._status.hide()
        place = index.data(Qt.ItemDataRole.UserRole)
        if place is not None:
            self._input.setText(place.label)
            self.place_selected.emit(place)
