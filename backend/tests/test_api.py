import os
import time

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def auth(client, email="u@example.com"):
    r = client.post("/auth/register", json={"email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def wait_complete(client, h, fid, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        f = client.get(f"/files/{fid}", headers=h).json()
        if f["status"] in ("complete", "failed"):
            return f
        time.sleep(0.05)
    raise AssertionError("upload did not finish")


def test_auth_required_and_login(client):
    assert client.get("/files").status_code == 401
    h = auth(client)
    assert client.get("/auth/me", headers=h).json()["email"] == "u@example.com"
    assert client.post("/auth/login", json={"email": "u@example.com", "password": "nope"}).status_code == 401
    assert client.post("/auth/register", json={"email": "u@example.com", "password": "password123"}).status_code == 400


def test_full_flow(client):
    h = auth(client)
    assert client.post("/files/upload", headers=h, files={"file": ("a.txt", b"x")}).status_code == 400  # no accounts
    for n in ("one", "two"):
        assert client.post("/accounts/local", headers=h, json={"name": n, "quota_mb": 50}).status_code == 200
    data = os.urandom(900_000)
    r = client.post("/files/upload", headers=h, data={"folder": "/media"}, files={"file": ("clip.mp4", data)})
    assert r.status_code == 202 and r.json()["deduplicated"] is False
    fid = r.json()["file"]["id"]
    f = wait_complete(client, h, fid)
    assert f["status"] == "complete" and f["folder"] == "/media" and f["mime"] == "video/mp4"

    # download + range requests (what a <video> element does when seeking)
    assert client.get(f"/files/{fid}/download", headers=h).content == data
    r = client.get(f"/files/{fid}/stream", headers={**h, "Range": "bytes=800000-800099"})
    assert r.status_code == 206 and r.content == data[800000:800100]
    assert r.headers["content-range"] == "bytes 800000-800099/900000"
    assert client.get(f"/files/{fid}/stream", headers={**h, "Range": "bytes=900000-"}).status_code == 416
    # media elements authenticate with ?token=
    token = h["Authorization"][7:]
    assert client.get(f"/files/{fid}/stream?token={token}", headers={"Range": "bytes=0-9"}).content == data[:10]
    assert client.get(f"/files/{fid}/preview", headers=h).status_code == 200

    # same content again -> not stored twice
    again = client.post("/files/upload", headers=h, files={"file": ("copy.mp4", data)}).json()
    assert again["deduplicated"] is True and again["file"]["id"] == fid

    # folders, search, sort, rename/move
    listing = client.get("/files", headers=h).json()
    assert listing["folders"] == ["media"] and listing["files"] == []
    assert len(client.get("/files?folder=/media", headers=h).json()["files"]) == 1
    assert len(client.get("/files?q=CLIP", headers=h).json()["files"]) == 1
    assert client.patch(f"/files/{fid}", headers=h, json={"name": "renamed.mp4", "folder": "/"}).json()["name"] == "renamed.mp4"
    assert client.post(f"/files/{fid}/verify", headers=h).json() == {"ok": True, "error": None}

    s = client.get("/storage/summary", headers=h).json()
    assert s["files"] == 1 and s["capacity"] == 100 * 1024 * 1024 and len(s["accounts"]) == 2

    # another user cannot see it
    h2 = auth(client, "other@example.com")
    assert client.get(f"/files/{fid}", headers=h2).status_code == 404
    assert client.get(f"/files/{fid}/download", headers=h2).status_code == 404

    assert client.delete(f"/files/{fid}", headers=h).json()["ok"] is True
    assert client.get(f"/files/{fid}", headers=h).status_code == 404


def test_text_preview_is_plain_and_sandboxed(client):
    h = auth(client)
    client.post("/accounts/local", headers=h, json={"name": "one", "quota_mb": 10})
    fid = client.post("/files/upload", headers=h, files={"file": ("page.html", b"<script>alert(1)</script>")}).json()["file"]["id"]
    wait_complete(client, h, fid)
    r = client.get(f"/files/{fid}/preview", headers=h)
    assert r.headers["content-type"].startswith("text/plain") and r.headers["content-security-policy"] == "sandbox"
    zid = client.post("/files/upload", headers=h, files={"file": ("a.zip", b"PK\x03\x04" + os.urandom(100))}).json()["file"]["id"]
    wait_complete(client, h, zid)
    assert client.get(f"/files/{zid}/preview", headers=h).status_code == 415


def test_account_endpoints(client):
    h = auth(client)
    a = client.post("/accounts/local", headers=h, json={"name": "x", "quota_mb": 5}).json()
    assert "token_json" not in a and a["quota_total"] == 5 * 1024 * 1024
    assert client.get("/accounts/connect", headers=h).status_code == 503   # Google not configured in tests
    assert client.post(f"/accounts/{a['id']}/refresh", headers=h).status_code == 200
    assert client.delete(f"/accounts/{a['id']}", headers=h).status_code == 200
    assert client.get("/accounts", headers=h).json() == []
