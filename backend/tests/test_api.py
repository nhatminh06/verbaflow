import json
from array import array

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from verbaflow_api.config import Settings
from verbaflow_api.glossary.storage import GlossaryStore
from verbaflow_api.main import create_app

ORIGIN = {"origin": "http://127.0.0.1:5173"}
START = {
    "type": "start",
    "version": 1,
    "encoding": "pcm_s16le",
    "sample_rate_hz": 16000,
    "channels": 1,
    "frame_ms": 20,
}


def frame(amplitude: int) -> bytes:
    return array("h", [amplitude] * 320).tobytes()


@pytest.fixture
def client() -> TestClient:
    settings = Settings(stats_interval_seconds=0.0)
    return TestClient(create_app(settings))


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "protocol_version": 1}


def test_handshake_frame_stats_and_stop(client: TestClient) -> None:
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(START)
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(frame(0))
        stats = ws.receive_json()
        assert stats["type"] == "stats"
        assert stats["frames_received"] == 1
        assert stats["rms"] == 0
        ws.send_json({"type": "stop"})
        assert ws.receive_json() == {"type": "stopped", "frames_received": 1}
    assert client.app.state.session_registry.count == 0


def test_synthetic_amplitude_changes_activity(client: TestClient) -> None:
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(START)
        ws.receive_json()
        ws.send_bytes(frame(0))
        silence = ws.receive_json()
        ws.send_bytes(frame(16000))
        loud = ws.receive_json()
        assert loud["rms"] > silence["rms"] + 0.4
        assert loud["activity"] is True


@pytest.mark.parametrize(
    ("first", "expected"),
    [
        ({"binary": b"x" * 640}, "audio_before_ready"),
        ({**START, "version": 2}, "invalid_control"),
        ({**START, "encoding": "wav"}, "invalid_control"),
        ({"type": "mystery"}, "unknown_control"),
    ],
)
def test_rejects_invalid_initial_messages(client: TestClient, first: dict, expected: str) -> None:
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        if "binary" in first:
            ws.send_bytes(first["binary"])
        else:
            ws.send_text(json.dumps(first))
        assert ws.receive_json() == {"type": "error", "code": expected}


@pytest.mark.parametrize("size", [639, 641, 4096])
def test_rejects_wrong_frame_size(client: TestClient, size: int) -> None:
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(START)
        ws.receive_json()
        ws.send_bytes(b"x" * size)
        assert ws.receive_json()["code"] == "invalid_frame_size"


def test_origin_is_required(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect) as error, client.websocket_connect("/api/audio/ws"):
        pass
    assert error.value.code == 1008


def test_http_api_rejects_cross_site_origin_and_untrusted_host(client: TestClient) -> None:
    assert (
        client.get("/api/health", headers={"Origin": "https://attacker.example"}).status_code == 403
    )
    assert client.get("/api/health", headers={"Host": "attacker.example"}).status_code == 400
    assert client.get("/api/health", headers=ORIGIN).status_code == 200


def test_session_frame_limit_releases_capacity() -> None:
    client = TestClient(create_app(Settings(max_frames_per_session=1)))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json({**START, "asr": False})
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(frame(0))
        ws.send_bytes(frame(0))
        assert ws.receive_json() == {"type": "error", "code": "frame_limit"}
    assert client.app.state.session_registry.count == 0


def test_capacity_limit() -> None:
    client = TestClient(create_app(Settings(max_sessions=1)))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as first:
        first.send_json(START)
        first.receive_json()
        with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as second:
            second.send_json(START)
            assert second.receive_json()["code"] == "capacity_exceeded"


def test_two_sessions_are_isolated_and_release_capacity() -> None:
    client = TestClient(create_app(Settings(max_sessions=2)))
    with (
        client.websocket_connect("/api/audio/ws", headers=ORIGIN) as first,
        client.websocket_connect("/api/audio/ws", headers=ORIGIN) as second,
    ):
        first.send_json({**START, "asr": False})
        second.send_json({**START, "asr": False})
        first_ready = first.receive_json()
        second_ready = second.receive_json()
        assert first_ready["session_id"] != second_ready["session_id"]
        assert client.app.state.session_registry.count == 2
        first.send_json({"type": "stop"})
        second.send_json({"type": "stop"})
        assert first.receive_json()["type"] == "stopped"
        assert second.receive_json()["type"] == "stopped"
    assert client.app.state.session_registry.count == 0


def test_repeated_sessions_release_capacity(client: TestClient) -> None:
    for _ in range(10):
        with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
            ws.send_json({**START, "asr": False})
            assert ws.receive_json()["type"] == "ready"
            ws.send_json({"type": "stop"})
            assert ws.receive_json()["type"] == "stopped"
        assert client.app.state.session_registry.count == 0


def test_duplicate_start_is_rejected(client: TestClient) -> None:
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(START)
        ws.receive_json()
        ws.send_json(START)
        assert ws.receive_json()["code"] == "duplicate_start"


def test_idle_session_is_expired() -> None:
    client = TestClient(create_app(Settings(max_session_seconds=0.5)))
    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(START)
        ws.receive_json()
        assert ws.receive_json() == {"type": "error", "code": "session_limit"}
    assert client.app.state.session_registry.count == 0


def test_terminology_session_snapshots_selected_glossary(tmp_path) -> None:
    store = GlossaryStore(str(tmp_path / "glossary.sqlite3"))
    client = TestClient(create_app(Settings(), glossary_store=store))
    created = client.post(
        "/api/glossaries",
        json={"name": "Robotics", "domain": "automation", "enabled": True},
    ).json()
    glossary_id = created["glossary_id"]
    client.post(
        f"/api/glossaries/{glossary_id}/entries",
        json={
            "source_language": "en",
            "target_language": "es",
            "source_term": "robot arm",
            "preferred_translation": "brazo robótico",
        },
    )
    revision = store.get(glossary_id).revision

    with client.websocket_connect("/api/audio/ws", headers=ORIGIN) as ws:
        ws.send_json(
            {
                **START,
                "asr": False,
                "translate": True,
                "target_language": "es",
                "terminology": True,
                "glossary_id": glossary_id,
                "retrieval_mode": "exact",
            }
        )
        assert ws.receive_json()["type"] == "ready"
        assert ws.receive_json() == {
            "type": "terminology_ready",
            "glossary_id": glossary_id,
            "glossary_revision": revision,
            "retrieval_mode": "exact",
        }
        ws.send_json({"type": "stop"})
        assert ws.receive_json()["type"] == "stopped"
