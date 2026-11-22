from astroshem.astrology.decans import CHALDEAN_FACES, face_at_longitude


def test_chaldean_faces_repeat_across_signs_and_wrap_at_aries():
    assert [face.start_longitude for face in CHALDEAN_FACES] == list(range(0, 360, 10))
    expected_cycle = ("Mars", "Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter")
    assert tuple(face.ruler for face in CHALDEAN_FACES) == expected_cycle * 5 + ("Mars",)
    assert face_at_longitude(9.99999).ruler == "Mars"
    assert face_at_longitude(10).ruler == "Sun"
    assert face_at_longitude(30).degree_range == "0°–10° Taurus"
    assert face_at_longitude(-0.001).degree_range == "20°–30° Pisces"
    assert face_at_longitude(360) is face_at_longitude(0)
