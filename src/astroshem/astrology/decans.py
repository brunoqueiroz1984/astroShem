from dataclasses import dataclass

from ..zodiac import SIGN_NAMES


DECAN_WIDTH = 10

# The Chaldean cycle starts with Mars at 0° Aries and continues across signs.
_RULERS = (
    ("Mars", "♂"),
    ("Sun", "☉"),
    ("Venus", "♀"),
    ("Mercury", "☿"),
    ("Moon", "☽"),
    ("Saturn", "♄"),
    ("Jupiter", "♃"),
)


@dataclass(frozen=True, slots=True)
class ChaldeanFace:
    start_longitude: int
    ruler: str
    glyph: str

    @property
    def degree_range(self) -> str:
        sign_index, start = divmod(self.start_longitude, 30)
        return f"{start}°–{start + DECAN_WIDTH}° {SIGN_NAMES[sign_index]}"


CHALDEAN_FACES = tuple(
    ChaldeanFace(index * DECAN_WIDTH, *_RULERS[index % len(_RULERS)])
    for index in range(360 // DECAN_WIDTH)
)


def face_at_longitude(longitude: float) -> ChaldeanFace:
    return CHALDEAN_FACES[int((longitude % 360) // DECAN_WIDTH)]
