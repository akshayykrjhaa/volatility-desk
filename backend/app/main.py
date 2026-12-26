import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.rate_limit import RateLimiter
from app.api.routes import forecast, health
from app.config import settings
from app.errors import DeskError
from app.schemas.forecast import ErrorBody
from app.services.volatility import fitting

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    fitting.shutdown()


app = FastAPI(title="Volatility Desk API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["GET"]
)
app.include_router(health.router)
app.include_router(forecast.router)
limiter = RateLimiter(settings.rate_limit_per_minute)


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(ErrorBody(code=code, message=message).model_dump(), status_code=status)


@app.middleware("http")
async def limit_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    client = request.client.host if request.client else "unknown"
    if request.url.path.startswith("/api/") and not limiter.allow(client):
        return _error(429, "rate_limited", "Too many requests. Wait a minute and try again.")
    return await call_next(request)


@app.exception_handler(DeskError)
async def desk_error(_: Request, exc: DeskError) -> JSONResponse:
    return _error(exc.status_code, exc.code, str(exc))


@app.exception_handler(RequestValidationError)
async def bad_input(_: Request, __: RequestValidationError) -> JSONResponse:
    return _error(422, "invalid_input", "That is not a valid symbol or search.")


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error", exc_info=exc)
    return _error(500, "internal_error", "Something went wrong while building the forecast.")
