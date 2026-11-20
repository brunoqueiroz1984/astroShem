from html import escape

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from ..shem.catalog import Catalog


class ShemPanel(QWidget):
    angel_changed = pyqtSignal(object)

    def __init__(self, catalog: Catalog) -> None:
        super().__init__()
        self._catalog = catalog
        self._rows: dict[int, QListWidgetItem] = {}
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search by angel name or number")
        self._search.setAccessibleName("Search angels")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._filter)
        self._search.returnPressed.connect(self._focus_results)

        self._list = QListWidget()
        self._list.setAccessibleName("Shem HaMephorash angels")
        self._list.setAlternatingRowColors(True)
        self._list.currentItemChanged.connect(self._selection_changed)
        self._count = QLabel()
        self._count.setObjectName("mutedLabel")
        source = QLabel(
            f'<a href="{escape(catalog.source_url)}" style="color: #e0b77c;">'
            f"{escape(catalog.source_title)}</a>"
        )
        source.setOpenExternalLinks(True)
        source.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 16)
        layout.setSpacing(10)
        layout.addWidget(self._search)
        layout.addWidget(self._count)
        layout.addWidget(self._list, 1)
        layout.addWidget(source)
        self._filter("")

    def select_angel(self, number: int) -> None:
        if number not in self._rows:
            self._search.clear()
        item = self._rows[number]
        self._list.setCurrentItem(item)
        self._list.scrollToItem(item)
        self._list.setFocus()

    def _filter(self, query: str) -> None:
        previous = self._list.currentItem()
        previous_number = previous.data(Qt.ItemDataRole.UserRole) if previous else None
        results = self._catalog.search(query)
        self._list.blockSignals(True)
        self._rows.clear()
        self._list.clear()
        for angel in results:
            item = QListWidgetItem(f"{angel.number:02d}   {angel.name}  ·  {angel.degree_range}")
            item.setData(Qt.ItemDataRole.UserRole, angel.number)
            self._list.addItem(item)
            self._rows[angel.number] = item
        current = self._rows.get(previous_number)
        if current is not None:
            self._list.setCurrentItem(current)
        self._list.blockSignals(False)
        self._selection_changed(current)
        self._count.setText(f"{len(results)} of {len(self._catalog.angels)} angels")

    def _selection_changed(
        self, current: QListWidgetItem | None, previous: QListWidgetItem | None = None
    ) -> None:
        self.angel_changed.emit(current.data(Qt.ItemDataRole.UserRole) if current else None)

    def _focus_results(self) -> None:
        if self._list.count():
            if self._list.currentRow() < 0:
                self._list.setCurrentRow(0)
            self._list.setFocus()
