from fastapi import APIRouter

from verbaflow_api.audio.protocol import PROTOCOL_VERSION

router = APIRouter()


@router.get("/api/health")
async def health() -> dict[str, str | int]:
    return {"status": "ok", "protocol_version": PROTOCOL_VERSION}
