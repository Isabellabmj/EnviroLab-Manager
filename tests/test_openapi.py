from unittest.mock import patch

import pytest

from envirolab_manager.app import create_app
from envirolab_manager.models.sample import AnalysisStatus, SampleStatus


@pytest.fixture
def client():
    with patch("envirolab_manager.app.get_database"):
        app = create_app()
        app.testing = True
        return app.test_client()


def test_swagger_ui(client):
    response = client.get("/docs")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert "SwaggerUIBundle(" in response.text
    assert 'url: "/openapi.json"' in response.text


def test_openapi_routes_and_authentication(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.get_json()
    assert spec["openapi"] == "3.0.3"
    assert spec["security"] == [{"FirebaseAuth": []}]
    scheme = spec["components"]["securitySchemes"]["FirebaseAuth"]
    assert scheme["type"] == "http" and scheme["scheme"] == "bearer"
    assert spec["paths"]["/health"]["get"]["security"] == []
    assert client.get("/health").get_json() == {"status": "ok"}

    for rule in client.application.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        path = rule.rule.replace("<", "{").replace(">", "}")
        for method in rule.methods - {"OPTIONS", "HEAD"}:
            operation = spec["paths"][path][method.lower()]
            assert operation.get("security", spec["security"]) == spec["security"]
            assert {"401", "403", "503"} <= operation["responses"].keys()
            if method in {"POST", "PATCH"}:
                assert operation["requestBody"]["required"]
            url = path.format(number="S1", analysis_id="A1")
            assert client.open(url, method=method).status_code == 401


def test_openapi_statuses_and_references(client):
    spec = client.get("/openapi.json").get_json()
    schemas = spec["components"]["schemas"]
    assert schemas["SampleStatus"]["enum"] == list(SampleStatus)
    assert schemas["AnalysisStatus"]["enum"] == list(AnalysisStatus)

    # Følg alle interne referencer, så en manglende definition får testen til at fejle.
    def check_references(value):
        if isinstance(value, dict):
            if "$ref" in value:
                target = spec
                for key in value["$ref"].removeprefix("#/").split("/"):
                    target = target[key]
            for item in value.values():
                check_references(item)
        elif isinstance(value, list):
            for item in value:
                check_references(item)

    check_references(spec)
