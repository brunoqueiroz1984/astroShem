from math import atan2, cos, degrees, hypot, radians, sin

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QWidget

from ..shem.catalog import SECTOR_WIDTH, Angel, Catalog


WHEEL_RADIUS = 50.0
RING_INNER_RADIUS = 52.0
RING_OUTER_RADIUS = 59.0
RING_COLORS = ("#443541", "#443d30", "#263e4d", "#303855")


def _circle(radius: float) -> QRectF:
    return QRectF(-radius, -radius, 2 * radius, 2 * radius)


def _sector_path(start: float) -> QPainterPath:
    outer = _circle(RING_OUTER_RADIUS)
    inner = _circle(RING_INNER_RADIUS)
    path = QPainterPath()
    path.arcMoveTo(outer, start)
    path.arcTo(outer, start, SECTOR_WIDTH)
    path.arcTo(inner, start + SECTOR_WIDTH, -SECTOR_WIDTH)
    path.closeSubpath()
    return path


class ChartView(QWidget):
    angel_clicked = pyqtSignal(int)

    def __init__(self, catalog: Catalog) -> None:
        super().__init__()
        self._catalog = catalog
        self._wheel: QSvgRenderer | None = None
        self._seventh_cusp = 0.0
        self._ring_visible = True
        self._selected: int | None = None
        self._hovered: int | None = None
        self.setMouseTracking(True)
        self.setMinimumSize(430, 430)
        self.setAccessibleName("Astrological wheel and Shem zodiac ring")

    def set_chart(self, wheel: QSvgRenderer, seventh_cusp: float) -> None:
        self._wheel = wheel
        self._seventh_cusp = seventh_cusp
        self._clear_hover()
        self.update()

    def set_ring_visible(self, visible: bool) -> None:
        self._ring_visible = visible
        self._clear_hover()
        self.update()

    def set_selected_angel(self, number: int | None) -> None:
        self._selected = number
        self.update()

    def _scale(self) -> float:
        radius = RING_OUTER_RADIUS if self._ring_visible else WHEEL_RADIUS
        return min(self.width(), self.height()) / (2 * (radius + 2))

    def _ring_angel(self, position: QPointF) -> Angel | None:
        if self._wheel is None or not self._ring_visible:
            return None
        x = (position.x() - self.width() / 2) / self._scale()
        y = (position.y() - self.height() / 2) / self._scale()
        if not RING_INNER_RADIUS <= hypot(x, y) <= RING_OUTER_RADIUS:
            return None
        return self._catalog.at_longitude(self._seventh_cusp + degrees(atan2(-y, x)))

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._wheel is None:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = self._scale()
        painter.translate(self.width() / 2, self.height() / 2)
        painter.save()
        painter.scale(scale, scale)
        self._wheel.render(painter, _circle(WHEEL_RADIUS))
        painter.restore()
        if self._ring_visible:
            self._draw_ring(painter, scale)

    def _draw_ring(self, painter: QPainter, scale: float) -> None:
        painter.save()
        painter.scale(scale, scale)
        # The modern wheel places cusp seven at the right, with longitude
        # increasing counterclockwise, the same convention as Qt arcs.
        for angel in self._catalog.angels:
            selected = angel.number == self._selected
            hovered = angel.number == self._hovered
            sign_index = angel.start_longitude // 30
            fill = "#c49d62" if selected else RING_COLORS[sign_index % len(RING_COLORS)]
            fill_color = QColor(fill)
            if hovered:
                fill_color = fill_color.lighter(145)
            border = "#ffdc9e" if selected else "#52617c"
            painter.setPen(QPen(QColor(border), 0.24 if selected else 0.12))
            painter.setBrush(fill_color)
            painter.drawPath(_sector_path(angel.start_longitude - self._seventh_cusp))
        painter.restore()

        font = painter.font()
        font.setPixelSize(round(3.2 * scale))
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        label_radius = (RING_INNER_RADIUS + RING_OUTER_RADIUS) / 2 * scale
        label_size = (RING_OUTER_RADIUS - RING_INNER_RADIUS) * scale
        for angel in self._catalog.angels:
            angle = radians(angel.start_longitude - self._seventh_cusp + SECTOR_WIDTH / 2)
            x = label_radius * cos(angle)
            y = -label_radius * sin(angle)
            bounds = QRectF(x - label_size / 2, y - label_size / 2, label_size, label_size)
            color = "#171b29" if angel.number == self._selected else "#eaf0fc"
            painter.setPen(QColor(color))
            painter.drawText(bounds, Qt.AlignmentFlag.AlignCenter, str(angel.number))

    def _clear_hover(self) -> None:
        self._hovered = None
        self.setToolTip("")
        self.unsetCursor()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        angel = self._ring_angel(event.position())
        if angel:
            self._hovered = angel.number
            self.setToolTip(f"{angel.number}. {angel.name} · {angel.degree_range}")
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self._clear_hover()
        self.update()

    def leaveEvent(self, event) -> None:
        self._clear_hover()
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            angel = self._ring_angel(event.position())
            if angel:
                self.angel_clicked.emit(angel.number)
                return
        super().mousePressEvent(event)
