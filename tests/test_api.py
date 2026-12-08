import pytest
from fastapi.testclient import TestClient

from conftest import FakeJudge, RecordingNotifier, make_job
from jobhunter.api import api, get_app
from jobhunter.sources import FixtureSource
from jobhunter.wiring import App


@pytest.fixture
def client(settings, session_factory, store):
    app = App(settings, session_factory, FixtureSource(settings.fixture_path), store,
              FakeJudge(), RecordingNotifier())
    api.dependency_overrides[get_app] = lambda: app
    yield TestClient(api)
    api.dependency_overrides.clear()


def test_scan_then_list_and_update(client):
    result = client.post("/scan").json()
    assert result["new"] == 5

    notified = client.get("/jobs", params={"status": "notified"}).json()
    assert {j["id"] for j in notified} == {"sample-001", "sample-002", "sample-005"}
    assert all(j["proposal_draft"] for j in notified)

    r = client.patch("/jobs/sample-001", json={"status": "applied"})
    assert r.status_code == 200 and r.json()["status"] == "applied"
    assert client.patch("/jobs/nope", json={"status": "applied"}).status_code == 404


def test_manual_job(client):
    job = make_job(id="manual-1", title="RAG chatbot fix").model_dump(mode="json")
    r = client.post("/jobs/manual", json=job)
    assert r.status_code == 200 and r.json()["status"] == "drafted"
    assert client.post("/jobs/manual", json=job).status_code == 409
