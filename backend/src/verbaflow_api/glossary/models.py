from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Language = Literal["en", "es"]


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GlossaryCreate(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    domain: str = Field(min_length=1, max_length=120)
    enabled: bool = True


class GlossaryUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    domain: str | None = Field(default=None, min_length=1, max_length=120)
    enabled: bool | None = None


class EntryCreate(StrictModel):
    source_language: Language
    target_language: Language
    source_term: str = Field(min_length=1, max_length=160)
    preferred_translation: str = Field(min_length=1, max_length=160)
    alternatives: list[str] = Field(default_factory=list, max_length=12)
    example_context: str | None = Field(default=None, max_length=500)
    disambiguation_note: str | None = Field(default=None, max_length=500)
    case_sensitive: bool = False
    enabled: bool = True

    @field_validator("target_language")
    @classmethod
    def languages_must_differ(cls, value: str, info: object) -> str:
        source = getattr(info, "data", {}).get("source_language")
        if source == value:
            raise ValueError("languages_must_differ")
        return value

    @field_validator("alternatives")
    @classmethod
    def normalize_alternatives(cls, values: list[str]) -> list[str]:
        cleaned = [" ".join(value.split()) for value in values if value.strip()]
        if any(len(value) > 160 for value in cleaned):
            raise ValueError("alternative_too_long")
        return list(dict.fromkeys(cleaned))


class GlossaryRecord(GlossaryCreate):
    glossary_id: str
    revision: int
    created_at: str
    updated_at: str


class EntryRecord(EntryCreate):
    entry_id: str
    glossary_id: str
    created_at: str
    updated_at: str


class GlossaryDetail(GlossaryRecord):
    entries: list[EntryRecord]


class ImportRequest(StrictModel):
    format: Literal["json", "csv"]
    content: str = Field(min_length=1)
