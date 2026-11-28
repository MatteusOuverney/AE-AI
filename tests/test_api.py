import asyncio

import httpx
import pytest
from sqlalchemy.exc import OperationalError

from ae_ai.api.main import app, create_app
from ae_ai.database.session import get_session


@pytest.fixture
def request_api():
    def request(method, path, *, application=app, **kwargs):
        async def run():
            transport = httpx.ASGITransport(app=application)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.request(method, path, **kwargs)

        return asyncio.run(run())

    return request


def test_openapi_describes_resources_and_crud(request_api):
    assert request_api("GET", "/docs").status_code == 200
    paths = request_api("GET", "/openapi.json").json()["paths"]
    assert set(paths["/api/v1/students"]) == {"get", "post"}
    assert set(paths["/api/v1/students/{student_id}"]) == {"get", "patch", "delete"}
    assert paths["/api/v1/results"]["get"]["responses"]["200"]
    assert paths["/api/v1/filters"]["get"]["responses"]["200"]


def test_invalid_body_omits_submitted_values(request_api):
    response = request_api("POST", "/api/v1/students", json={
        "id": "invalid id", "name": " ", "unknown": "secret demonstration",
    })
    assert response.status_code == 422
    assert {error["loc"][-1] for error in response.json()["detail"]} == {"id", "name", "unknown"}
    assert "secret demonstration" not in response.text


def test_invalid_query_and_path(request_api):
    response = request_api("GET", "/api/v1/results?period=2026-2&limit=0")
    assert response.status_code == 422
    assert {error["loc"][-1] for error in response.json()["detail"]} == {"period", "limit"}
    assert request_api("GET", "/api/v1/students/invalid%20id").status_code == 422
    assert request_api("GET", "/api/v1/filters?unrecognized=value").status_code == 422


def test_database_error_is_reported_without_connection_details(request_api):
    application = create_app()

    def unavailable():
        raise OperationalError("SELECT 1", {"password": "database-secret"}, RuntimeError("network error"))

    application.dependency_overrides[get_session] = unavailable
    response = request_api("GET", "/api/v1/health", application=application)
    assert response.status_code == 503
    assert response.json() == {"detail": "Banco de dados indisponível."}


def test_dashboard_and_static_files_are_served_from_frontend_only(request_api, tmp_path):
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("<h1>AE-AI</h1>", encoding="utf-8")
    (frontend / "styles.css").write_text("h1 { color: teal; }", encoding="utf-8")
    (tmp_path / "private-note.md").write_text("internal", encoding="utf-8")
    application = create_app(frontend)
    assert "<h1>AE-AI</h1>" in request_api("GET", "/", application=application).text
    asset = request_api("GET", "/static/styles.css", application=application)
    assert asset.status_code == 200 and "text/css" in asset.headers["content-type"]
    assert request_api("GET", "/static/%2e%2e/private-note.md", application=application).status_code == 404
