import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from verbaflow_api.config import Settings
from verbaflow_api.glossary.models import EntryCreate, GlossaryCreate
from verbaflow_api.glossary.retrieval import TerminologyRetriever
from verbaflow_api.glossary.service import TerminologyTranslationService
from verbaflow_api.glossary.storage import GlossaryStore
from verbaflow_api.main import create_app
from verbaflow_api.translation.engine import Translation


def entry(
    source: str = "end effector", target: str = "efector final", **values: object
) -> EntryCreate:
    return EntryCreate(
        source_language="en",
        target_language="es",
        source_term=source,
        preferred_translation=target,
        **values,
    )


def store(tmp_path: Path, limit: int = 20) -> GlossaryStore:
    return GlossaryStore(str(tmp_path / "glossaries.sqlite3"), limit)


def test_crud_revision_duplicate_direction_and_cleanup(tmp_path: Path) -> None:
    database = store(tmp_path)
    glossary = database.create(GlossaryCreate(name="Robotics", domain="Automation"))
    added = database.add_entry(glossary.glossary_id, entry())
    assert database.detail(glossary.glossary_id).revision == 2
    with pytest.raises(ValueError, match="duplicate_entry"):
        database.add_entry(glossary.glossary_id, entry(target="terminal"))
    with pytest.raises(ValueError, match="languages_must_differ"):
        EntryCreate(
            source_language="en",
            target_language="en",
            source_term="latency",
            preferred_translation="latency",
        )
    database.update_entry(added.entry_id, entry(target="efector de extremo"))
    assert database.entry(added.entry_id).preferred_translation == "efector de extremo"
    database.delete_entry(added.entry_id)
    database.delete(glossary.glossary_id)
    assert database.list() == []


def test_json_csv_import_is_atomic_and_csv_export_is_formula_safe(tmp_path: Path) -> None:
    database = store(tmp_path)
    glossary = database.create(GlossaryCreate(name="Robotics", domain="Automation"))
    valid = entry().model_dump()
    invalid = {**valid, "source_term": ""}
    with pytest.raises(ValidationError):
        database.import_content(glossary.glossary_id, json.dumps([valid, invalid]), "json")
    assert database.detail(glossary.glossary_id).entries == []

    csv_content = (
        "source_language,target_language,source_term,preferred_translation,alternatives,example_context,disambiguation_note,case_sensitive,enabled\n"
        "en,es,latency,latencia,delay|lag,,,false,true\n"
    )
    database.import_content(glossary.glossary_id, csv_content, "csv")
    database.add_entry(glossary.glossary_id, entry("=unsafe", "seguro"))
    exported = database.export_csv(glossary.glossary_id)
    assert "'=unsafe" in exported
    assert json.loads(database.export_json(glossary.glossary_id))[0]["source_language"] == "en"


class FakeEmbeddings:
    def __init__(self) -> None:
        self.calls = 0

    def encode(self, texts: list[str]) -> np.ndarray:
        self.calls += 1
        return np.asarray(
            [[1.0, 0.0] if "lat" in text.casefold() else [0.0, 1.0] for text in texts]
        )


def test_exact_unicode_boundaries_overlap_semantic_threshold_and_revision_cache(
    tmp_path: Path,
) -> None:
    database = store(tmp_path)
    glossary = database.create(GlossaryCreate(name="Robotics", domain="Automation"))
    database.add_entry(glossary.glossary_id, entry("control", "control"))
    database.add_entry(glossary.glossary_id, entry("control loop", "bucle de control"))
    database.add_entry(glossary.glossary_id, entry("latency", "latencia"))
    snapshot = database.detail(glossary.glossary_id)
    embeddings = FakeEmbeddings()
    retriever = TerminologyRetriever(Settings(terminology_semantic_threshold=0.7), embeddings)
    exact, _ = retriever.retrieve(
        "The control loop is stable, not uncontrolled.", snapshot, "en", "es", "exact"
    )
    assert [match.entry.source_term for match in exact] == ["control loop"]
    semantic, _ = retriever.retrieve("Latency is low.", snapshot, "en", "es", "semantic")
    assert semantic[0].entry.source_term == "latency"
    retriever.retrieve("Latency again.", snapshot, "en", "es", "semantic")
    assert embeddings.calls == 3  # one index build plus one query per request
    database.add_entry(glossary.glossary_id, entry("emergency stop", "parada de emergencia"))
    retriever.retrieve("Latency.", database.detail(glossary.glossary_id), "en", "es", "semantic")
    assert embeddings.calls == 5  # revision invalidated the index


class FakeTranslator:
    def __init__(self, output: str) -> None:
        self.output = output

    def state(self, source: str, target: str) -> str:
        return "ready"

    def translate(self, text: str, source: str, target: str) -> Translation:
        return Translation(self.output, "fake/marian")


def test_guidance_normalizes_only_verified_alternative_and_falls_back(tmp_path: Path) -> None:
    database = store(tmp_path)
    glossary = database.create(GlossaryCreate(name="Robotics", domain="Automation"))
    database.add_entry(
        glossary.glossary_id,
        entry(alternatives=["actuador final"], example_context="robot tool"),
    )
    snapshot = database.detail(glossary.glossary_id)
    retriever = TerminologyRetriever(Settings(), FakeEmbeddings())
    guided = TerminologyTranslationService(FakeTranslator("Use el actuador final."), retriever)
    result = guided.translate("Use the end effector.", "en", "es", snapshot, "exact")
    assert result.text == "Use el efector final."
    assert result.terminology_applied is True
    fallback = TerminologyTranslationService(FakeTranslator("Use la herramienta."), retriever)
    result = fallback.translate("Use the end effector.", "en", "es", snapshot, "exact")
    assert result.text == "Use la herramienta."
    assert result.terminology_fallback is True


def test_glossary_api_crud_import_and_size_limit(tmp_path: Path) -> None:
    settings = Settings(
        glossary_db_path=str(tmp_path / "api.sqlite3"), glossary_import_max_bytes=20
    )
    client = TestClient(create_app(settings))
    created = client.post("/api/glossaries", json={"name": "Robotics", "domain": "Automation"})
    assert created.status_code == 201
    glossary_id = created.json()["glossary_id"]
    assert (
        client.post(f"/api/glossaries/{glossary_id}/entries", json=entry().model_dump()).status_code
        == 201
    )
    assert len(client.get(f"/api/glossaries/{glossary_id}").json()["entries"]) == 1
    oversized = client.post(
        f"/api/glossaries/{glossary_id}/import",
        json={"format": "json", "content": "[" + " " * 30 + "]"},
    )
    assert oversized.status_code == 413

    malformed = client.post(
        f"/api/glossaries/{glossary_id}/import",
        json={"format": "json", "content": "[{}]"},
    )
    assert malformed.status_code == 422
    assert malformed.json() == {"detail": "invalid_import"}


def test_glossary_storage_failure_has_stable_noncontent_error(tmp_path: Path) -> None:
    database = store(tmp_path)
    client = TestClient(create_app(Settings(), glossary_store=database))
    database.list = lambda: (_ for _ in ()).throw(sqlite3.OperationalError("private path"))  # type: ignore[method-assign]
    response = client.get("/api/glossaries")
    assert response.status_code == 503
    assert response.json() == {"detail": "glossary_storage_unavailable"}
