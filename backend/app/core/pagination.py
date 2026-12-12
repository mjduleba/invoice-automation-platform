"""Limit/offset paging shared by every list endpoint."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 200


@dataclass(frozen=True, slots=True)
class PageParams:
    """Validated paging window for a list query."""

    limit: int
    offset: int


def get_page_params(
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PageParams:
    """Read `limit` and `offset` query params.

    Args:
        limit: Max items to return (1-200, default 50).
        offset: Items to skip (0 or more).

    Raises:
        RequestValidationError: Raised by FastAPI when a bound is broken.

    Returns:
        PageParams for the query.
    """
    return PageParams(limit=limit, offset=offset)


# Route parameter type: `page: PageParamsDep`
PageParamsDep = Annotated[PageParams, Depends(get_page_params)]


class Page[ItemT](BaseModel):
    """One page of a list, plus the total count across all pages."""

    items: list[ItemT]
    total: int
