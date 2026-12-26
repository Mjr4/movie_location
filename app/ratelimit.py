from fastapi import Request
from fastapi.responses import JSONResponse
from limits import parse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from . import config

parse(config.RATE_LIMIT)  # falla al arrancar si RATE_LIMIT es inválido, no en la primera request


def client_ip(request: Request) -> str:
    # La última entrada de X-Forwarded-For la agrega el edge de Railway (la IP que vio);
    # las anteriores las controla el cliente y no son confiables.
    # ponytail: asume un solo proxy delante; si se agrega Cloudflare, tomar la penúltima.
    # getlist: el header puede venir repetido y .get() solo devolvería la primera línea.
    last = ",".join(request.headers.getlist("x-forwarded-for")).split(",")[-1].strip()
    return last or get_remote_address(request)


# El límite se lee en cada request (callable) para poder sobreescribirlo en tests.
limiter = Limiter(
    key_func=client_ip,
    # application_limits: un contador por IP para toda la API; default_limits cuenta por URL (/movies/1, /movies/2...).
    application_limits=[lambda: config.RATE_LIMIT],
    headers_enabled=True,
)


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    # Debe ser sync: SlowAPIMiddleware ignora los handlers async y usa el default.
    default = _rate_limit_exceeded_handler(request, exc)
    headers = {k: v for k, v in default.headers.items() if k.startswith(("retry-after", "x-ratelimit"))}
    return JSONResponse(
        status_code=429,
        content={"detail": "Demasiadas solicitudes, intente nuevamente más tarde"},
        headers=headers,
    )
