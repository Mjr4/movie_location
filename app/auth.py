import secrets

from fastapi import HTTPException, Request, Security
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from starlette.routing import Match

from . import config

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

INVALID_KEY_DETAIL = "API key inválida o ausente"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def is_valid_key(key: str | None) -> bool:
    # config.API_KEYS se lee en cada request (no se importa por valor) para poder sobreescribirlo en tests.
    # Si API_KEYS está vacío, ninguna key es válida: la API falla cerrada en vez de quedar abierta.
    # Se comparan bytes: compare_digest lanza TypeError con strings no ASCII.
    return bool(key) and any(secrets.compare_digest(key.encode(), valid.encode()) for valid in config.API_KEYS)


def require_api_key(key: str | None = Security(api_key_header)):
    # Declara la seguridad por ruta (botón Authorize de /docs) y queda como segunda barrera.
    if not is_valid_key(key):
        raise HTTPException(status_code=401, detail=INVALID_KEY_DETAIL)


async def reject_writes_without_key(request: Request, call_next):
    # FastAPI lee el body antes de resolver las dependencias: sin este middleware, cualquiera
    # podría hacer que el servidor cargue en memoria un body enorme sin tener key.
    # Solo aplica a rutas que existen: el resto (404/405/307) no gasta rate limit, y responder distinto
    # según la key permitiría adivinarla sin freno.
    if (
        request.method not in SAFE_METHODS
        and any(route.matches(request.scope)[0] == Match.FULL for route in request.app.routes)
        and not is_valid_key(request.headers.get("X-API-Key"))
    ):
        return JSONResponse(status_code=401, content={"detail": INVALID_KEY_DETAIL})
    return await call_next(request)
