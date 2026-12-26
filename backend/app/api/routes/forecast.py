from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.schemas.forecast import ErrorBody, ForecastResponse, SearchResponse
from app.services import forecasts

router = APIRouter(
    prefix="/api/v1",
    responses={code: {"model": ErrorBody} for code in (404, 422, 429, 503)},
)

Symbol = Annotated[str, Path(pattern=r"^[A-Za-z0-9^][A-Za-z0-9.^=&\-]{0,19}$")]
SearchText = Annotated[str, Query(min_length=1, max_length=40, pattern=r"^[\w .&^'\-]+$")]


@router.get("/forecast/{symbol}")
def forecast(symbol: Symbol) -> ForecastResponse:
    return forecasts.get_forecast(symbol.upper())


@router.get("/search")
def search(q: SearchText) -> SearchResponse:
    return forecasts.search_symbols(q.strip())
