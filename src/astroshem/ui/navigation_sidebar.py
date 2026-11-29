from enum import IntEnum

from PyQt6.QtCore import QPointF, QSettings, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


COLLAPSED_KEY = "ui/navigationCollapsed"


class Page(IntEnum):
    HOME = 1
    SUBJECTS = 2
    TRANSITS = 3


def _line_icon(*strokes: tuple[tuple[float, float], ...]) -> QIcon:
    pixmap = QPixmap(36, 36)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(
        QColor("#a8b5cf"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin,
    ))
    for stroke in strokes:
        painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in stroke]))
    painter.end()
    return QIcon(pixmap)


class NavigationSidebar(QWidget):
    page_requested = pyqtSignal(object)

    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        self.setObjectName("navigationSidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._settings = settings

        self._toggle = QPushButton()
        self._toggle.setObjectName("navigationToggle")
        self._toggle.setIcon(_line_icon(
            ((2, 3), (16, 3), (16, 15), (2, 15), (2, 3)),
            ((7, 3), (7, 15)),
        ))
        self._toggle.setIconSize(QSize(18, 18))
        self._toggle.setFixedSize(36, 36)
        self._toggle.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._toggle.clicked.connect(self._toggle_collapsed)

        self._brand = QLabel("AstroShem")
        self._brand.setObjectName("navigationBrand")
        header = QHBoxLayout()
        header.setSpacing(4)
        header.addWidget(self._toggle)
        header.addWidget(self._brand, 1)

        home = self._destination("Home", "navigateHome", _line_icon(
            ((2, 8), (9, 2.5), (16, 8)),
            ((4, 6.5), (4, 15.5), (7, 15.5), (7, 11), (11, 11), (11, 15.5), (14, 15.5), (14, 6.5)),
        ))
        subjects = self._destination("Subjects", "navigateSubjects", _line_icon(
            ((3, 3), (13, 3), (13, 13), (3, 13), (3, 3)),
            ((15.5, 5.5), (15.5, 15.5), (5.5, 15.5)),
            ((5.5, 6.5), (10.5, 6.5)),
            ((5.5, 9.5), (9, 9.5)),
        ))
        transits = self._destination("Transits", "navigateTransits", _line_icon(
            ((9, 2.5), (13.6, 4.4), (15.5, 9), (13.6, 13.6), (9, 15.5), (4.4, 13.6), (2.5, 9), (4.4, 4.4), (9, 2.5)),
            ((3.5, 14.5), (14.5, 3.5)),
            ((11, 3.5), (14.5, 3.5), (14.5, 7)),
        ))
        self._buttons = {Page.HOME: home, Page.SUBJECTS: subjects, Page.TRANSITS: transits}
        destinations = QButtonGroup(self)
        destinations.idClicked.connect(lambda page: self.page_requested.emit(Page(page)))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(7, 19, 9, 12)
        layout.setSpacing(4)
        layout.addLayout(header)
        layout.addSpacing(12)
        for page, button in self._buttons.items():
            destinations.addButton(button, page)
            layout.addWidget(button)
        layout.addStretch(1)
        collapsed = settings.value(COLLAPSED_KEY, False, type=bool) if settings is not None else False
        self._set_collapsed(collapsed)

    @staticmethod
    def _destination(label: str, name: str, icon: QIcon) -> QPushButton:
        button = QPushButton(icon, label)
        button.setObjectName(name)
        button.setProperty("navigationDestination", True)
        button.setAccessibleName(label)
        button.setToolTip(label)
        button.setIconSize(QSize(18, 18))
        button.setFixedHeight(36)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.setCheckable(True)
        return button

    def set_active_page(self, page: Page) -> None:
        self._buttons[page].setChecked(True)

    def _toggle_collapsed(self) -> None:
        self._set_collapsed(not self._collapsed)
        if self._settings is not None:
            self._settings.setValue(COLLAPSED_KEY, self._collapsed)
            self._settings.sync()

    def _set_collapsed(self, collapsed: bool) -> None:
        self._collapsed = collapsed
        self._brand.setVisible(not collapsed)
        for button in self._buttons.values():
            button.setText("" if collapsed else button.accessibleName())
        self.setFixedWidth(52 if collapsed else 168)
        label = "Expand sidebar" if collapsed else "Collapse sidebar"
        self._toggle.setAccessibleName(label)
        self._toggle.setToolTip(label)
