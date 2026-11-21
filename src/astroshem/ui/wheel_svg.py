from copy import deepcopy
from math import isfinite
from xml.etree import ElementTree


SVG = "{http://www.w3.org/2000/svg}"
KERYKEION = "{https://www.kerykeion.net/}"
ASPECT_EMPHASIS = 2.5

# Keep the namespaces Qt uses to resolve glyph references when serializing a variant.
ElementTree.register_namespace("", SVG[1:-1])
ElementTree.register_namespace("xlink", "http://www.w3.org/1999/xlink")
ElementTree.register_namespace("kr", KERYKEION[1:-1])


class WheelSvg:
    def __init__(self, data: bytes) -> None:
        try:
            self._root = ElementTree.fromstring(data)
        except ElementTree.ParseError:
            self._root = None

    def glyph_centers(self) -> dict[str, tuple[float, float]]:
        if self._root is None:
            return {}

        centers = {}
        for group in self._root.iter(SVG + "g"):
            if group.get(KERYKEION + "node") != "ChartPoint":
                continue
            point_id = group.get(KERYKEION + "slug")
            try:
                x = float(group.get(KERYKEION + "cx", "nan"))
                y = float(group.get(KERYKEION + "cy", "nan"))
            except ValueError:
                continue
            if point_id and isfinite(x) and isfinite(y):
                centers[point_id] = (x, y)
        return centers

    def with_emphasized_aspects(self, point_id: str) -> bytes | None:
        if self._root is None:
            return None

        root = deepcopy(self._root)
        changed = False
        for group in root.iter(SVG + "g"):
            if group.get(KERYKEION + "node") != "Aspect":
                continue
            if point_id not in (group.get(KERYKEION + "from"), group.get(KERYKEION + "to")):
                continue
            for line in group.iter(SVG + "line"):
                try:
                    width = float(line.get("stroke-width", "1"))
                except ValueError:
                    continue
                line.set("stroke-width", str(width * ASPECT_EMPHASIS))
                changed = True
        return ElementTree.tostring(root) if changed else None
