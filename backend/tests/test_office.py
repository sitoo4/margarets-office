"""Local integration checks. Tests rebuild the inspection from the registered fixture."""

import json
import re
import hashlib
from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app.server import app, PREFIX
from app.services.inspection import build


@pytest.fixture(scope="module")
def client():
    with TestClient(
        app, base_url="http://127.0.0.1:5196", client=("127.0.0.1", 4180)
    ) as c:
        yield c


def test_dataset(client):
    body = client.get(PREFIX)
    assert len(body.json()["snapshots"]) == 1
    (version,) = body.json()["snapshots"]
    assert version["source"] == "simulation" and not version["publicApproved"]
    s = client.get(PREFIX + "/" + version["snapshotId"]).json()
    assert len(s["tasks"]) == 75
    assert len(s["risks"]) == 27
    assert len(s["followUps"]) == len(s["reportCandidates"]) == 23
    assert s["history"]["available"] is False
    assert s["snapshot"]["businessDate"] == "2026-05-25"
    assert body.headers["cache-control"] == "no-store"
    assert set(s["followUps"]) == set(s["reportCandidates"])
    assert len(s["fields"]) == 34
    assert all(
        len(t["raw"]) == 34
        and all(t["raw"][str(k)] is None for k in t["redactedColumns"])
        for t in s["tasks"].values()
    )
    assert all(
        all(
            p.startswith("P") or p.startswith("seat")
            for group in t["roles"].values()
            for p in group
        )
        for t in s["tasks"].values()
    )


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/docs"),
        ("GET", "/redoc"),
        ("GET", "/openapi.json"),
        ("POST", "/api/upload"),
        ("POST", "/api/send"),
        ("PUT", "/api/write"),
        ("GET", "/.git/config"),
        ("GET", "/assets/../backend/data/requirements.json"),
        ("GET", "/api/pmo/snapshots/unknown"),
        ("GET", "/api/pmo/snapshots?date=2025-01-01"),
        ("GET", "/backend/data/requirements.json"),
        ("DELETE", "/"),
        ("GET", "/src/App.tsx"),
        ("POST", PREFIX),
    ],
)
def test_closed(client, method, path):
    assert client.request(method, path).status_code in (403, 404, 405)


@pytest.mark.parametrize(
    "headers",
    [
        {"host": "example.invalid"},
        {"origin": "https://example.invalid"},
        {"sec-fetch-site": "cross-site"},
        {"content-length": "8"},
    ],
)
def test_boundary(client, headers):
    assert client.get(PREFIX, headers=headers).status_code == 403


def test_contacts(client):
    snapshot = app.state.snapshot
    visible = [
        h
        for h in snapshot["followUps"].values()
        if snapshot["tasks"][h["taskId"]]["normalized"]["status"] != "已评估待确认"
    ]
    assert len(visible) == 14
    assert len({h["taskId"] for h in visible}) == 14
    assert all(h["question"] for h in visible)
    assert all(h["rule"] in snapshot["tasks"][h["taskId"]]["ruleHits"] for h in visible)
    assert sum(len(h["collaborators"]) for h in visible) == 2
    assert all(
        not h["collaborators"] or h["rule"] == "S11_TEST_PROGRESS_DUE" for h in visible
    )
    assert (
        Counter(h["rule"] for h in snapshot["risks"])
        == snapshot["summary"]["ruleCounts"]
    )
    assert all(
        snapshot["reportCandidates"][k]["taskId"] == v["taskId"]
        for k, v in snapshot["followUps"].items()
    )


def test_safe_data(client):
    raw = Path(__file__).resolve().parents[1] / "data" / "requirements.json"
    release = json.loads(raw.read_text("utf8"))
    assert len(release["records"]) == 75
    assert all(
        row.keys()
        <= set(release["columns"])
        | {
            "quotedEffortDaysRecorded",
            "plannedEffortDaysRecorded",
            "actualEffortDaysRecorded",
        }
        for row in release["records"]
    )
    for row in release["records"]:
        for key in ["plannedEffortDays", "actualEffortDays", "quotedEffortDays"]:
            assert key not in row
        for name in ("pmoNote", "document", "devProgressNote"):
            assert row.get(name) in (None, "recorded")
    assert not re.search(
        r"https?://|\\.xlsx|mailto:|[\\w.]+@[a-zA-Z0-9]+\\.",
        json.dumps(app.state.snapshot, ensure_ascii=False),
        re.I,
    )
    assert build()["summary"] == app.state.snapshot["summary"]


def test_distribution(client):
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if not (dist / "index.html").exists():
        pytest.skip("Build the office first")
    assert client.get("/").status_code == 200
    for asset in (dist / "assets").rglob("*"):
        if asset.is_file():
            assert (
                client.get(
                    "/assets/" + asset.relative_to(dist / "assets").as_posix()
                ).status_code
                == 200
            )


def test_unknown_fixture_fails_closed(monkeypatch):
    fixture = Path(__file__).resolve().parents[1] / "data" / "requirements.json"
    original = Path.read_bytes

    def read(path):
        if path == fixture:
            return original(path) + b" "
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", read)
    with pytest.raises(ValueError, match="revision"):
        build()


def test_engine_signature(client):
    obj = app.state.snapshot
    rows = sorted(obj["tasks"].items())
    result = [
        (key, t["normalized"]["status"], t["ruleHits"], t["followUpIds"], t["roles"])
        for key, t in rows
    ]
    digest = hashlib.sha256(
        json.dumps(result, ensure_ascii=False, sort_keys=True).encode("utf8")
    ).hexdigest()
    assert digest == "89fce4cc9e81d9e90724c78894f2f8f8925c5c7aa4b6cd102383be97ec5ed9cc"


def test_disabled_integrations(client):
    for uri in [
        "/api/messages",
        "/api/upload",
        "/api/files",
        "/api/workflows",
        "/api/daily-reports",
        "/api/admin",
        "/api/inspect",
        "/api/export",
        "/debug/character-slicer",
        "/assets/private.json",
    ]:
        assert client.get(uri).status_code == 404
        assert client.post(uri, content=b"blocked").status_code == 403
