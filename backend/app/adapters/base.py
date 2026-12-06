from typing import Protocol

from app.services.source_base import SourceSearchResult


class SourceAdapter(Protocol):
    source: str

    async def search(
        self,
        reference: dict,
        stop_callback=None,
    ) -> SourceSearchResult: ...
