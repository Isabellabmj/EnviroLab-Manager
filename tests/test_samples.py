from datetime import UTC, datetime
from unittest.mock import Mock, patch

import pytest
from google.api_core.exceptions import NotFound

from envirolab_manager.app import create_app
from envirolab_manager.config.firebase_config import get_database

NOW = datetime(2026, 1, 1, tzinfo=UTC)
DATA = {
    "sample_type": "Vand",
    "deadline": "2026-01-01T01:00:00Z",
    "analyses": [
        {"method": "A", "estimated_minutes": 10},
        {"method": "B", "estimated_minutes": 90},
    ],
}


@pytest.fixture
def api():
    # Alle databasekald går til mocks, også ved oprettelse og opdatering
    with (
        patch("envirolab_manager.app.get_database") as connect,
        patch(
            "envirolab_manager.app.auth.verify_id_token", return_value={"uid": "admin"}
        ),
    ):
        db = connect.return_value
        collections = {name: Mock() for name in ("samples", "sampleAnalyses", "users")}
        db.collection.side_effect = collections.__getitem__
        collections["samples"].document.return_value.id = "S1"
        app = create_app()
        app.testing = True
        query = collections["users"].where.return_value.limit.return_value
        query.stream.return_value = [
            document({"name": "Test", "active": True, "role": "ADMIN"})
        ]
        client = app.test_client()
        client.environ_base["HTTP_AUTHORIZATION"] = "Bearer mock"
        yield client, collections, db.batch.return_value


def document(data):
    doc = Mock()
    doc.to_dict.return_value = data
    return doc


def test_create_filter_and_prioritize(api):
    client, collections, batch = api
    response = client.post("/api/samples", json=DATA)
    assert response.status_code == 201
    assert response.json["sample_number"] == "S1"
    batch.commit.assert_called_once()
    sample, first, second = [call.args[1] for call in batch.create.call_args_list]
    assert sample["analysis_methods"] == ["A", "B"]
    assert first["sample_number"] == second["sample_number"] == "S1"
    assert first["id"] != second["id"]
    collections["samples"].stream.return_value = [document(sample)]
    collections["sampleAnalyses"].stream.return_value = [
        document(first),
        document(second),
        document({**second, "status": "COMPLETED"}),
    ]
    assert client.get(
        "/api/samples?status=RECEIVED&method=A&sample_type=Vand"
    ).json == [response.json]
    assert client.get("/api/samples?method=C").json == []
    with patch("envirolab_manager.services.sample_service.datetime") as clock:
        clock.now.return_value = NOW
        tasks = client.get("/api/analyses").json
    assert [task["buffer_minutes"] for task in tasks] == [-30, 50, -30]
    assert tasks[-1]["status"] == "COMPLETED"


@pytest.mark.parametrize(
    "changes",
    [
        {"deadline": "2026-01-01T12:00:00"},
        {"sample_type": " "},
        {"analyses": []},
        {"analyses": DATA["analyses"] * 2},
        {"analyses": [{"method": "A", "estimated_minutes": 0}]},
    ],
)
def test_invalid_sample(api, changes):
    client, _, batch = api
    assert client.post("/api/samples", json={**DATA, **changes}).status_code == 400
    batch.commit.assert_not_called()


@pytest.mark.parametrize(
    "role, active, expected",
    [
        ("LAB_TECHNICIAN", True, 204),
        ("LAB_TECHNICIAN", False, 400),
        ("ADMIN", True, 400),
    ],
)
def test_assignment(api, role, active, expected):
    client, collections, _ = api
    user = document(
        {
            "role": role,
            "active": active,
            "name": "Test",
            "email": "test@example.org",
            "createdAt": NOW,
        }
    )
    user.id = "U1"
    collections["users"].stream.return_value = [user]
    changes = {"assigned_to": "U1", "status": "IN_PROGRESS", "estimated_minutes": 20}
    assert client.patch("/api/analyses/A1", json=changes).status_code == expected
    update = collections["sampleAnalyses"].document.return_value.update
    if expected == 204:
        update.assert_called_once_with(changes)
    else:
        update.assert_not_called()


def test_sample_update(api):
    client, collections, _ = api
    update = collections["samples"].document.return_value.update
    for changes in ({}, {"status": "PENDING"}, {"deadline": None}):
        assert client.patch("/api/samples/S1", json=changes).status_code == 400
    update.assert_not_called()
    changes = {"deadline": NOW.isoformat(), "status": "COMPLETED"}
    assert client.patch("/api/samples/S1", json=changes).status_code == 204
    update.assert_called_once_with({"deadline": NOW, "status": "COMPLETED"})
    update.side_effect = NotFound("missing")
    assert client.patch("/api/samples/S1", json=changes).status_code == 404


def test_wrong_project():
    with (
        patch("firebase_admin.get_app"),
        patch("firebase_admin.firestore.client") as client,
    ):
        client.return_value.project = "other"
        with pytest.raises(RuntimeError):
            get_database()
