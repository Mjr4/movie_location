import pytest

from .conftest import make_movie, make_location

HUGE = 10**20  # no entra en un entero de la base


@pytest.mark.parametrize("field", ["title", "year", "directors", "genres"])
def test_movie_update_rejects_null(client, field):
    movie_id = make_movie(client).json()["id"]
    assert client.put(f"/movies/{movie_id}", json={field: None}).status_code == 400
    assert client.get("/movies/").json()[0][field]  # el dato sigue y el listado responde


@pytest.mark.parametrize("field", ["name", "country"])
def test_location_update_rejects_null(client, field):
    location_id = make_location(client).json()["id"]
    assert client.put(f"/locations/{location_id}", json={field: None}).status_code == 400
    assert client.get("/locations/").json()[0][field]


def test_optional_fields_can_be_cleared_with_null(client):
    movie_id = make_movie(client, imdb_id="tt1").json()["id"]
    location_id = make_location(client, latitude=1, longitude=2).json()["id"]
    assert client.put(f"/movies/{movie_id}", json={"imdb_id": None}).json()["imdb_id"] is None
    r = client.put(f"/locations/{location_id}", json={"city": None, "latitude": None, "longitude": None})
    assert r.status_code == 200
    assert r.json()["city"] is r.json()["latitude"] is None


@pytest.mark.parametrize("path", ["/movies/", "/locations/", "/movie-locations/"])
@pytest.mark.parametrize("skip", [-1, HUGE])
def test_skip_out_of_range(client, path, skip):
    assert client.get(path, params={"skip": skip}).status_code == 400


@pytest.mark.parametrize("method,path,body", [
    ("GET", f"/movies/{HUGE}", None),
    ("GET", f"/movies/{HUGE}/locations", None),
    ("PUT", f"/movies/{HUGE}", {}),
    ("DELETE", f"/movies/{HUGE}", None),
    ("GET", f"/locations/{HUGE}", None),
    ("PUT", f"/locations/{HUGE}", {}),
    ("DELETE", f"/locations/{HUGE}", None),
    ("DELETE", f"/movie-locations/{HUGE}", None),
    ("POST", "/movie-locations/", {"movie_id": HUGE, "location_id": 1}),
    ("POST", "/movies/", {"title": "X", "year": HUGE}),
    ("POST", "/import/movies", {"movies": [{"imdb_id": "tt1", "title": "X", "year": HUGE}]}),
])
def test_huge_integers_are_rejected(client, method, path, body):
    assert client.request(method, path, json=body).status_code == 400


@pytest.mark.parametrize("coords", [{"latitude": 91}, {"latitude": -91}, {"longitude": 181}, {"longitude": -181}])
def test_coordinates_out_of_range(client, coords):
    location_id = make_location(client, latitude=1, longitude=2).json()["id"]
    assert make_location(client, **coords).status_code == 400
    assert client.put(f"/locations/{location_id}", json=coords).status_code == 400


def test_nan_coordinate_is_rejected(client):
    r = client.post(
        "/locations/", content='{"name": "L", "country": "X", "latitude": NaN}',
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 400


def test_coordinates_at_the_edges_are_valid(client):
    assert make_location(client, latitude=90, longitude=-180).status_code == 201
