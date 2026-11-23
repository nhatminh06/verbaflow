import sqlite3

from fastapi import APIRouter, HTTPException, Response
from pydantic import ValidationError

from verbaflow_api.config import Settings
from verbaflow_api.glossary.models import EntryCreate, GlossaryCreate, GlossaryUpdate, ImportRequest
from verbaflow_api.glossary.storage import GlossaryStore


def build_glossary_router(store: GlossaryStore, settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/api/glossaries", tags=["glossaries"])

    def call(function: object, *args: object) -> object:
        try:
            return function(*args)  # type: ignore[operator]
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc.args[0])) from exc
        except ValidationError as exc:
            raise HTTPException(422, detail="invalid_import") from exc
        except ValueError as exc:
            raise HTTPException(409, detail=str(exc)) from exc
        except sqlite3.Error as exc:
            raise HTTPException(503, detail="glossary_storage_unavailable") from exc

    @router.get("")
    def list_glossaries() -> object:
        return call(store.list)

    @router.post("", status_code=201)
    def create_glossary(value: GlossaryCreate) -> object:
        return call(store.create, value)

    @router.get("/{glossary_id}")
    def read_glossary(glossary_id: str) -> object:
        return call(store.detail, glossary_id)

    @router.patch("/{glossary_id}")
    def update_glossary(glossary_id: str, value: GlossaryUpdate) -> object:
        return call(store.update, glossary_id, value)

    @router.delete("/{glossary_id}", status_code=204)
    def delete_glossary(glossary_id: str) -> Response:
        call(store.delete, glossary_id)
        return Response(status_code=204)

    @router.post("/{glossary_id}/entries", status_code=201)
    def add_entry(glossary_id: str, value: EntryCreate) -> object:
        return call(store.add_entry, glossary_id, value)

    @router.put("/{glossary_id}/entries/{entry_id}")
    def update_entry(glossary_id: str, entry_id: str, value: EntryCreate) -> object:
        existing = call(store.entry, entry_id)
        if existing.glossary_id != glossary_id:  # type: ignore[union-attr]
            raise HTTPException(404, detail="entry_not_found")
        return call(store.update_entry, entry_id, value)

    @router.delete("/{glossary_id}/entries/{entry_id}", status_code=204)
    def delete_entry(glossary_id: str, entry_id: str) -> Response:
        existing = call(store.entry, entry_id)
        if existing.glossary_id != glossary_id:  # type: ignore[union-attr]
            raise HTTPException(404, detail="entry_not_found")
        call(store.delete_entry, entry_id)
        return Response(status_code=204)

    @router.post("/{glossary_id}/import")
    def import_entries(glossary_id: str, request: ImportRequest) -> object:
        if len(request.content.encode("utf-8")) > settings.glossary_import_max_bytes:
            raise HTTPException(413, detail="import_too_large")
        return call(store.import_content, glossary_id, request.content, request.format)

    @router.get("/{glossary_id}/export/{format_name}")
    def export_entries(glossary_id: str, format_name: str) -> Response:
        if format_name == "json":
            return Response(
                str(call(store.export_json, glossary_id)), media_type="application/json"
            )
        if format_name == "csv":
            return Response(str(call(store.export_csv, glossary_id)), media_type="text/csv")
        raise HTTPException(404, detail="unsupported_export_format")

    return router
