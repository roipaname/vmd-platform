from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    """Is the process up? (load balancer / Kubernetes liveness)"""
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request) -> JSONResponse:
    """Can it do useful work? Checks the database. 503 takes it out of rotation."""
    try:
        await request.app.state.db.ping()
    except Exception:  # noqa: BLE001  any DB failure means "not ready"
        return JSONResponse({"status": "unavailable", "database": "down"}, status_code=503)
    return JSONResponse({"status": "ok", "database": "up"})
