from html import escape

from PyQt6.QtCore import QEvent, QObject, QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView, QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..shem.catalog import Catalog
from .angel_details import angel_details_html


class ShemPanel(QWidget):
    angel_changed = pyqtSignal(object)

    def __init__(self, catalog: Catalog) -> None:
        super().__init__()
        self._catalog = catalog
        self._rows: dict[int, QTreeWidgetItem] = {}
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search by angel name or number")
        self._search.setAccessibleName("Search angels")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._filter)
        self._search.returnPressed.connect(self._focus_results)

        self._list = QTreeWidget()
        self._list.setObjectName("shemAngelList")
        self._list.setAccessibleName("Shem HaMephorash angels")
        self._list.setHeaderHidden(True)
        self._list.setIndentation(16)
        self._list.setAlternatingRowColors(True)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._list.setExpandsOnDoubleClick(False)
        self._list.currentItemChanged.connect(self._selection_changed)
        self._list.itemExpanded.connect(self._show_details)
        self._list.viewport().installEventFilter(self)
        self._count = QLabel()
        self._count.setObjectName("mutedLabel")
        source = QLabel(
            f'<a href="{escape(catalog.source_url)}" style="color: #e0b77c;">'
            f"{escape(catalog.source_title)} · Magick.ly</a>"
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
        item.setExpanded(True)
        self._scroll_to_header(item)
        self._list.setFocus()

    def clear_angel(self) -> None:
        self._list.setCurrentItem(None)

    def _filter(self, query: str) -> None:
        previous = self._list.currentItem()
        previous_number = previous.data(0, Qt.ItemDataRole.UserRole) if previous else None
        results = self._catalog.search(query)
        self._list.blockSignals(True)
        self._rows.clear()
        self._list.clear()
        header_height = self._list.fontMetrics().height() + 12
        for angel in results:
            item = QTreeWidgetItem([f"{angel.number:02d}   {angel.name}  ·  {angel.degree_range}"])
            item.setData(0, Qt.ItemDataRole.UserRole, angel.number)
            item.setSizeHint(0, QSize(0, header_height))
            detail_row = QTreeWidgetItem(item)
            detail_row.setFlags(Qt.ItemFlag.NoItemFlags)
            self._list.addTopLevelItem(item)
            self._rows[angel.number] = item
        current = self._rows.get(previous_number)
        if current is not None:
            self._list.setCurrentItem(current)
        self._list.blockSignals(False)
        self._selection_changed(current)
        self._count.setText(f"{len(results)} of {len(self._catalog.angels)} angels")

    def _selection_changed(
        self, current: QTreeWidgetItem | None, previous: QTreeWidgetItem | None = None
    ) -> None:
        if previous is not None:
            previous.setExpanded(False)
        if current is not None:
            current.setExpanded(True)
        self.angel_changed.emit(current.data(0, Qt.ItemDataRole.UserRole) if current else None)

    def _show_details(self, item: QTreeWidgetItem) -> None:
        if self._list.currentItem() is not item:
            self._list.setCurrentItem(item)
        detail_row = item.child(0)
        if self._list.itemWidget(detail_row, 0) is None:
            number = item.data(0, Qt.ItemDataRole.UserRole)
            details = QLabel(angel_details_html(self._catalog.details_by_number.get(number)))
            details.setObjectName("angelDetails")
            details.setTextFormat(Qt.TextFormat.RichText)
            details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            details.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            details.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            details.setWordWrap(True)
            details.setMargin(12)
            self._list.setItemWidget(detail_row, 0, details)
        self._resize_details()
        self._scroll_to_header(item)

    def _scroll_to_header(self, item: QTreeWidgetItem) -> None:
        self._list.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtTop)

    def _resize_details(self) -> None:
        current = self._list.currentItem()
        if current is None or not current.isExpanded():
            return
        detail_row = current.child(0)
        details = self._list.itemWidget(detail_row, 0)
        if details is None:
            return
        # The header and its detail child each occupy one indentation level.
        width = max(1, self._list.viewport().width() - 2 * self._list.indentation())
        height = details.heightForWidth(width)
        if height != detail_row.sizeHint(0).height():
            detail_row.setSizeHint(0, QSize(0, height))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._list.viewport() and event.type() == QEvent.Type.Resize:
            self._resize_details()
        return super().eventFilter(watched, event)

    def _focus_results(self) -> None:
        if self._list.topLevelItemCount():
            if self._list.currentItem() is None:
                self._list.setCurrentItem(self._list.topLevelItem(0))
            self._list.setFocus()
