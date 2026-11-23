from pathlib import Path

import pytest

from verbaflow_api.config import Settings
from verbaflow_api.tts.piper import VOICE_PATHS, VOICE_SHA256, verify_sha256


def test_voice_integrity_check_accepts_expected_and_rejects_tampering(tmp_path: Path) -> None:
    voice = tmp_path / "voice.onnx"
    voice.write_bytes(b"known voice bytes")
    verify_sha256(voice, "1505996e0a79b034d98abfb7cecff066802f69a66692402980e73dc3aebcbaa2")
    voice.write_bytes(b"tampered")
    with pytest.raises(RuntimeError, match="voice_integrity_error"):
        verify_sha256(voice, "1505996e0a79b034d98abfb7cecff066802f69a66692402980e73dc3aebcbaa2")


def test_default_voices_are_allowlisted_and_hash_pinned() -> None:
    settings = Settings()
    for voice_id in (settings.tts_en_voice, settings.tts_es_voice):
        assert voice_id in VOICE_PATHS
        assert all(len(digest) == 64 for digest in VOICE_SHA256[voice_id])
