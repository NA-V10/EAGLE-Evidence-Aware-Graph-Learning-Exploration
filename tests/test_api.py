from __future__ import annotations

import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from conftest import CORPUS  # noqa: E402
from eagle.api.app import create_app  # noqa: E402
from eagle.config import Settings  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("EAGLE_API_KEYS", json.dumps({
        "k-alice": {"workspaces": ["team"], "principals": ["alice"]},
        "k-admin": {"workspaces": ["team"], "principals": ["admins"], "admin": True},
    }))
    return TestClient(create_app(Settings(env="test")))


def test_auth_required(client):
    assert client.get("/v1/workspaces/team/stats").status_code == 401
    assert client.get("/v1/workspaces/other/stats", headers={"X-API-Key": "k-alice"}).status_code == 403


def test_upload_retrieve_and_acl(client):
    h_admin, h_alice = {"X-API-Key": "k-admin"}, {"X-API-Key": "k-alice"}
    r = client.post("/v1/workspaces/team/documents?filename=deployment.md", content=(CORPUS / "deployment.md").read_bytes(), headers=h_admin)
    assert r.status_code == 200 and r.json()["status"] == "created"
    r = client.post("/v1/workspaces/team/documents?filename=secret.md&acl=admins",
                    content=b"# S\n\nThe Platform Cluster stores data in Vault Prime.\n", headers=h_admin)
    assert r.status_code == 200
    body = {"query": "Where does the Platform Cluster store data?"}
    alice = client.post("/v1/workspaces/team/retrieve", json=body, headers=h_alice).json()
    admin = client.post("/v1/workspaces/team/retrieve", json=body, headers=h_admin).json()
    assert not any("Vault Prime" in c["text"] for c in alice["chunks"])
    assert any("Vault Prime" in c["text"] for c in admin["chunks"])
    assert client.get("/v1/workspaces/team/merge-proposals", headers=h_alice).status_code == 403


def test_rejects_bad_input(client):
    h = {"X-API-Key": "k-admin"}
    assert client.post("/v1/workspaces/team/documents?filename=../x.md", content=b"x", headers=h).status_code == 400
    assert client.post("/v1/workspaces/team/documents?filename=x.pdf", content=b"not pdf", headers=h).status_code == 422
    assert client.post("/v1/workspaces/team/retrieve", json={"query": ""}, headers=h).status_code == 400
