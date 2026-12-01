from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

from smarthire.config import get_settings

DEFAULT_PAGE_SIZE = 20


@dataclass(frozen=True)
class PageRequest:
    limit: int
    offset: int


class Page[ItemT](BaseModel):
    items: list[ItemT]
    total: int
    limit: int
    offset: int


def read_page_request(
    limit: Annotated[
        int, Query(ge=1, description="Page size; values above MAX_PAGE_SIZE are capped")
    ] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PageRequest:
    return PageRequest(limit=min(limit, get_settings().max_page_size), offset=offset)


PageRequestQuery = Annotated[PageRequest, Depends(read_page_request)]
