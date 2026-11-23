from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PROTOCOL_VERSION = 1
FRAME_BYTES = 640
FRAME_SAMPLES = 320


class StrictMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class StartMessage(StrictMessage):
    type: Literal["start"]
    version: Literal[1]
    encoding: Literal["pcm_s16le"]
    sample_rate_hz: Literal[16000]
    channels: Literal[1]
    frame_ms: Literal[20]
    asr: bool = False
    language: Literal["auto", "en", "es"] = "auto"
    translate: bool = False
    target_language: Literal["en", "es"] | None = None
    tts: bool = False
    terminology: bool = False
    glossary_id: str | None = Field(default=None, min_length=1, max_length=64)
    retrieval_mode: Literal["exact", "semantic", "hybrid"] = "hybrid"
    provisional_translation: bool = False


class StopMessage(StrictMessage):
    type: Literal["stop"]


class PingMessage(StrictMessage):
    type: Literal["ping"]
    nonce: str = Field(min_length=1, max_length=64)


def message_type(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    value = payload.get("type")
    return value if isinstance(value, str) else None
