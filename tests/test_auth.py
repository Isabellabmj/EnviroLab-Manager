from unittest.mock import Mock, patch

import pytest
from firebase_admin import auth

from envirolab_manager.app import create_app


@pytest.fixture
def access():
    with (
        patch("envirolab_manager.app.get_database") as connect,
        patch(
            "envirolab_manager.app.auth.verify_id_token",
            return_value={"uid": "verified"},
        ) as verify,
    ):
        users = connect.return_value.collection.return_value
        client = create_app().test_client()
        yield client, verify, users


def test_public_health_and_protected_api(access):
    client, verify, _ = access
    assert client.get("/health").status_code == 200
    for rule in client.application.url_map.iter_rules():
        if rule.rule.startswith("/api/"):
            for method in rule.methods & {"GET", "POST", "PATCH"}:
                path = rule.rule.replace("<number>", "1").replace("<analysis_id>", "2")
                assert client.open(path, method=method).status_code == 401
    assert (
        client.get("/api/users", headers={"Authorization": "Basic mock"}).status_code
        == 401
    )
    verify.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [auth.InvalidIdTokenError, auth.ExpiredIdTokenError, auth.RevokedIdTokenError],
)
def test_invalid_token(access, error):
    client, verify, users = access
    if error is auth.ExpiredIdTokenError:
        verify.side_effect = error("Udløbet", ValueError())
    else:
        verify.side_effect = error("Ugyldigt")
    assert (
        client.get(
            "/api/users/me", headers={"Authorization": "Bearer mock"}
        ).status_code
        == 401
    )
    users.where.assert_not_called()


@pytest.mark.parametrize(
    "role,active,count,expected",
    [
        ("ADMIN", True, 1, 200),
        ("ADMIN", False, 1, 403),
        ("LAB_TECHNICIAN", True, 1, 403),
        ("ADMIN", True, 0, 403),
        ("ADMIN", True, 2, 403),
    ],
)
def test_admin_access(access, role, active, count, expected):
    client, verify, users = access
    doc = Mock()
    doc.to_dict.return_value = {"name": "Maja", "role": role, "active": active}
    users.where.return_value.limit.return_value.stream.return_value = [doc] * count
    response = client.get("/api/users/me", headers={"Authorization": "Bearer mock"})
    assert response.status_code == expected
    verify.assert_called_once_with("mock", check_revoked=True)
    lookup = users.where.call_args.kwargs["filter"]
    assert (lookup.field_path, lookup.value) == ("uid", "verified")
    if expected == 200:
        assert response.json == {"name": "Maja"}
