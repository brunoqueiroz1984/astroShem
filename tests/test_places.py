import socket

from astroshem.places import PlaceRepository


def test_bundled_city_search_matches_aliases_and_disambiguates_places_offline(monkeypatch):
    def unexpected_network(*args, **kwargs):
        raise AssertionError("City search attempted to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", unexpected_network)
    monkeypatch.setattr(socket.socket, "connect_ex", unexpected_network)
    repository = PlaceRepository()
    munich = repository.search("  MUNCHEN ")[0]
    assert "Bavaria, Germany" in munich.label
    assert munich.time_zone == "Europe/Berlin"
    assert munich == repository.search("München")[0]

    paris = repository.search("Paris")
    assert paris[0].label == "Paris, Île-de-France, France"
    assert paris[0].time_zone == "Europe/Paris"
    assert any(place.label == "Paris, Texas, United States" for place in paris)
    assert repository.search("b") == ()
    assert repository.search("zzzznoactualcity") == ()
