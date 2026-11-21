from dataclasses import dataclass
from math import atan2, cos, degrees, hypot, radians, sin

from PyQt6.QtCore import QByteArray, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush, QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen, QRadialGradient,
    QResizeEvent,
)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QWidget

from ..astrology.models import ChartPosition, ChartSnapshot
from ..shem.catalog import SECTOR_WIDTH, Angel, Catalog
from ..zodiac import format_sign_degree
from .wheel_svg import WheelSvg


WHEEL_RADIUS = 50.0
RING_INNER_RADIUS = 52.0
RING_OUTER_RADIUS = 59.0
RING_COLORS = ("#443541", "#443d30", "#263e4d", "#303855")


@dataclass(frozen=True, slots=True)
class _PlottedPoint:
    position: ChartPosition
    center: QPointF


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
        self._wheel_svg: WheelSvg | None = None
        self._emphasized_wheel: QSvgRenderer | None = None
        self._points: tuple[_PlottedPoint, ...] = ()
        self._hovered_point: _PlottedPoint | None = None
        self._selected_point: _PlottedPoint | None = None
        self._seventh_cusp = 0.0
        self._ring_visible = True
        self._selected: int | None = None
        self._hovered: int | None = None
        self.setMouseTracking(True)
        self.setMinimumSize(430, 430)
        self.setAccessibleName("Astrological wheel and Shem zodiac ring")

    def set_chart(self, wheel: QSvgRenderer, chart: ChartSnapshot) -> None:
        self._wheel = wheel
        self._seventh_cusp = chart.seventh_cusp
        self._wheel_svg = WheelSvg(chart.wheel_svg)
        positions = {position.point_id: position for position in chart.positions}
        view_box = wheel.viewBoxF()
        self._points = tuple(
            _PlottedPoint(
                positions[point_id],
                QPointF(
                    (x - view_box.left()) * 2 * WHEEL_RADIUS / view_box.width() - WHEEL_RADIUS,
                    (y - view_box.top()) * 2 * WHEEL_RADIUS / view_box.height() - WHEEL_RADIUS,
                ),
            )
            for point_id, (x, y) in self._wheel_svg.glyph_centers().items()
            if point_id in positions
        )
        self._clear_hover()
        self.clear_point_selection()

    def set_ring_visible(self, visible: bool) -> None:
        self._ring_visible = visible
        self._clear_hover()
        self.update()

    def set_selected_angel(self, number: int | None) -> None:
        self._selected = number
        if self._selected_point and number != self._point_angel(self._selected_point):
            self.clear_point_selection()
        else:
            self.update()

    def clear_point_selection(self) -> None:
        self._selected_point = None
        self._emphasized_wheel = None
        self.update()

    def _point_angel(self, point: _PlottedPoint) -> int:
        return self._catalog.at_longitude(point.position.longitude).number

    def _select_point(self, point: _PlottedPoint) -> None:
        # Opening the entry can clear a catalog filter and emit intermediate selections.
        self.angel_clicked.emit(self._point_angel(point))
        if self._selected_point is point:
            return
        self._selected_point = point
        self._emphasized_wheel = None
        if self._wheel_svg is not None:
            emphasized = self._wheel_svg.with_emphasized_aspects(point.position.point_id)
            if emphasized:
                renderer = QSvgRenderer(QByteArray(emphasized))
                if renderer.isValid():
                    self._emphasized_wheel = renderer
        self.update()

    def _scale(self) -> float:
        radius = RING_OUTER_RADIUS if self._ring_visible else WHEEL_RADIUS
        return min(self.width(), self.height()) / (2 * (radius + 2))

    def _wheel_position(self, position: QPointF) -> QPointF:
        center = QPointF(self.width() / 2, self.height() / 2)
        return (position - center) / self._scale()

    @staticmethod
    def _point_radius(scale: float) -> float:
        return min(16.0, max(8.0, 2.45 * scale))

    def _point_at(self, position: QPointF) -> _PlottedPoint | None:
        scale = self._scale()
        wheel_position = self._wheel_position(position)
        distance_limit = self._point_radius(scale) / scale
        nearest = None
        for point in self._points:
            offset = wheel_position - point.center
            distance = hypot(offset.x(), offset.y())
            if distance < distance_limit:
                nearest, distance_limit = point, distance
        return nearest

    def _ring_angel(self, position: QPointF) -> Angel | None:
        if self._wheel is None or not self._ring_visible:
            return None
        wheel_position = self._wheel_position(position)
        x, y = wheel_position.x(), wheel_position.y()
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
        renderer = self._emphasized_wheel or self._wheel
        renderer.render(painter, _circle(WHEEL_RADIUS))
        painter.restore()
        self._draw_point_highlights(painter, scale)
        if self._ring_visible:
            self._draw_ring(painter, scale)

    def _draw_point_highlights(self, painter: QPainter, scale: float) -> None:
        selected = self._selected_point
        hovered = self._hovered_point
        if selected is hovered:
            hovered = None
        if selected is None and hovered is None:
            return

        glow_radius = self._point_radius(scale) * 1.6
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for point in (selected, hovered):
            if point is None:
                continue
            center = point.center * scale
            glow = QRadialGradient(center, glow_radius)
            glow.setColorAt(0.0, QColor(250, 212, 151, 0))
            glow.setColorAt(0.45, QColor(250, 212, 151, 100))
            glow.setColorAt(1.0, QColor(250, 212, 151, 0))
            painter.setBrush(QBrush(glow))
            painter.drawEllipse(center, glow_radius, glow_radius)
        painter.restore()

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
        self._hovered_point = None
        self.setToolTip("")
        self.unsetCursor()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        point = self._point_at(event.position())
        angel = self._ring_angel(event.position()) if point is None else None
        number = angel.number if angel else None
        if point is self._hovered_point and number == self._hovered:
            return
        self._hovered_point, self._hovered = point, number
        if point is not None:
            position = point.position
            tooltip = f"{position.label} · {format_sign_degree(position.sign_degree)} {position.sign}"
            if position.retrograde is not None and position.point_id not in ("Ascendant", "Medium_Coeli"):
                tooltip += " · Retrograde" if position.retrograde else " · Direct"
            self.setToolTip(tooltip)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        elif angel:
            self.setToolTip(f"{angel.number}. {angel.name} · {angel.degree_range}")
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self._clear_hover()
        self.update()

    def leaveEvent(self, event) -> None:
        self._clear_hover()
        self.update()
        super().leaveEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        self._clear_hover()
        super().resizeEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            angel = self._ring_angel(event.position())
            if angel:
                self.angel_clicked.emit(angel.number)
                return
            point = self._point_at(event.position())
            if point is not None:
                self._select_point(point)
                return
            position = self._wheel_position(event.position())
            if hypot(position.x(), position.y()) <= WHEEL_RADIUS:
                self.clear_point_selection()
        super().mousePressEvent(event)
