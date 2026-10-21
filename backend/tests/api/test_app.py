from pathlib import Path

from fastapi.testclient import TestClient

from urjanetra.api.app import create_app
from urjanetra.settings import Settings


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_paths(client: TestClient) -> None:
    paths = client.get("/api/openapi.json").json()["paths"]

    assert "/api/sim/seek" in paths
    assert "/api/energy/series" in paths


def test_unknown_api_route_is_a_json_404(client: TestClient) -> None:
    response = client.get("/api/nothing-here")

    assert response.status_code == 404
    assert "message" in response.json()


def test_missing_seed_is_explained(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=tmp_path / "no-frontend"))

    with TestClient(app) as client:
        response = client.get("/api/sim")

    assert response.status_code == 503
    assert "urjanetra seed" in response.json()["message"]


def test_serves_frontend(tmp_path: Path, seeded_story: Path) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<title>UrjaNetra</title>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('ok')", encoding="utf-8")
    app = create_app(Settings(data_dir=tmp_path, frontend_dist=dist))

    with TestClient(app) as client:
        assert "UrjaNetra" in client.get("/").text
        assert "UrjaNetra" in client.get("/energy").text
        assert client.get("/assets/app.js").text == "console.log('ok')"
        assert client.get("/api/nothing-here").status_code == 404
