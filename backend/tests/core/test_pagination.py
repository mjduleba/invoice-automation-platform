import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.core.pagination import Page, PageParams, PageParamsDep


@pytest.fixture(autouse=True)
def add_paged_route(app: FastAPI) -> None:
    # Echoes the parsed paging window
    @app.get("/paged")
    async def paged(page: PageParamsDep) -> dict[str, int]:
        return {"limit": page.limit, "offset": page.offset}


async def test_defaults_to_50_from_start(client: AsyncClient) -> None:
    response = await client.get("/paged")
    assert response.json() == {"limit": 50, "offset": 0}


async def test_accepts_bounds(client: AsyncClient) -> None:
    response = await client.get("/paged", params={"limit": 200, "offset": 400})
    assert response.json() == {"limit": 200, "offset": 400}


@pytest.mark.parametrize(
    ("params", "field"),
    [({"limit": 0}, "limit"), ({"limit": 201}, "limit"), ({"offset": -1}, "offset")],
)
async def test_rejects_out_of_range(
    client: AsyncClient, params: dict[str, int], field: str
) -> None:
    response = await client.get("/paged", params=params)
    assert response.status_code == 400
    assert response.json()["errors"][0]["field"] == field


def test_page_serializes_items_and_total() -> None:
    page = Page[PageParams](items=[PageParams(limit=1, offset=0)], total=7)
    assert page.model_dump() == {"items": [{"limit": 1, "offset": 0}], "total": 7}
