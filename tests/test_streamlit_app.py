from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from streamlit.testing.v1 import AppTest


def test_refresh_does_not_resubmit_old_assignment():
    task = {
        "id": "T1",
        "sample_number": "S1",
        "method": "ICP",
        "deadline": "2027-01-01T10:00:00Z",
        "buffer_minutes": 10,
        "estimated_minutes": 30,
        "assigned_to": "U1",
        "status": "PENDING",
    }
    responses = {
        "me": {"name": "Test"},
        "analyses": [task],
        "lab-technicians": [
            {"id": "U1", "name": "Emil"},
            {"id": "U2", "name": "Sofie"},
        ],
    }
    updates = []

    def request(method, url, json, timeout, headers):
        req = httpx.Request(method, url)
        if method == "PATCH":
            updates.append(json)
            task.update(json)
            return httpx.Response(204, request=req)
        return httpx.Response(200, json=responses[url.split("/")[-1]], request=req)

    path = Path(__file__).parents[1] / "src/envirolab_manager/streamlit_app.py"
    with patch("httpx.request", request):
        app = AppTest.from_file(str(path), default_timeout=20)
        app.session_state["id_token"] = "mock"
        app.session_state["tabs"] = "Analyseopgaver"
        app.run()

        # En anden session ændrer opgaven, mens formularen er åben.
        task.update(assigned_to="U2", status="IN_PROGRESS", estimated_minutes=44)
        app.button[0].click().run()
        assert app.selectbox[1].value == "U2"
        assert app.selectbox[2].value == "IN_PROGRESS"
        assert app.number_input[0].value == 44

        app.number_input[0].set_value(50)
        app.button[-1].click().run()
        assert not app.exception
        assert updates == [{"estimated_minutes": 50}]


def test_login_logout(monkeypatch):
    monkeypatch.setenv("FIREBASE_API_KEY", "mock")
    path = Path(__file__).parents[1] / "src/envirolab_manager/streamlit_app.py"

    def request(method, url, headers, **kwargs):
        if headers.get("Authorization") != "Bearer mock":
            raise AssertionError("Mangler godkendelse")
        return httpx.Response(
            200,
            request=httpx.Request(method, url),
            json={"name": "Maja"} if url.endswith("/me") else [],
        )

    with patch("httpx.post") as login, patch("httpx.request", request):
        app = AppTest.from_file(str(path), default_timeout=20).run()
        assert not app.tabs
        login.return_value.status_code = 400
        for success in (False, True):
            if success:
                login.return_value.status_code = 200
                login.return_value.json.return_value = {"idToken": "mock"}
            app.text_input[0].set_value("test@example.org")
            app.text_input[1].set_value("mock")
            app.button[0].click().run()
            if not success:
                assert app.error and not app.tabs
        assert len(app.tabs) == 4 and "Maja" in app.text[0].value
        assert app.tabs[0].label == "Dashboard"
        assert [metric.value for metric in app.metric] == ["0"] * 4
        app.button[1].click().run()
        assert not app.tabs and "id_token" not in app.session_state


@pytest.mark.parametrize("code", [401, 403])
def test_access_denied(code):
    path = Path(__file__).parents[1] / "src/envirolab_manager/streamlit_app.py"
    response = httpx.Response(code, request=httpx.Request("GET", "http://localhost"))
    with patch("httpx.request", return_value=response):
        app = AppTest.from_file(str(path), default_timeout=20)
        app.session_state["id_token"] = "mock"
        app.run()
        assert app.error and not app.tabs and "id_token" not in app.session_state


def test_dashboard_with_data():
    responses = {
        "me": {"name": "Maja"},
        "lab-technicians": [{"id": "U1", "name": "Emil"}],
        "samples": [
            {
                "sample_number": "S1",
                "sample_type": "Jord",
                "deadline": "2020-07-01T10:00:00Z",
                "status": "RECEIVED",
            }
        ],
        "analyses": [
            {"assigned_to": "U1", "status": "PENDING", "estimated_minutes": 30}
        ],
    }

    def request(method, url, **kwargs):
        assert method == "GET"
        return httpx.Response(
            200, request=httpx.Request(method, url), json=responses[url.split("/")[-1]]
        )

    path = Path(__file__).parents[1] / "src/envirolab_manager/streamlit_app.py"
    with patch("httpx.request", request):
        app = AppTest.from_file(str(path), default_timeout=20)
        app.session_state["id_token"] = "mock"
        app.run()
        assert not app.exception
        assert [metric.value for metric in app.metric] == ["1", "1", "1", "0"]
        assert app.dataframe[0].value["Deadline"].tolist() == ["01.07.2020 12:00"]
