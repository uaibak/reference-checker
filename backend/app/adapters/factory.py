from sqlalchemy.orm import Session

from app.adapters.base import SourceAdapter
from app.adapters.fake import FakeSourceAdapter
from app.adapters.replay import ReplayScholarAdapter, ReplayWSCAdapter
from app.config import get_settings
from app.services.google_scholar_client import GoogleScholarClient
from app.services.wsc_client import WSCClient


def get_adapter(source: str, db: Session) -> SourceAdapter:
    settings = get_settings()
    mode = (
        settings.wsc_adapter if source == "wsc" else settings.scholar_adapter
    ) or settings.source_mode
    mode = mode.lower()

    if mode == "live":
        return WSCClient(db) if source == "wsc" else GoogleScholarClient(db)
    if mode == "replay":
        return ReplayWSCAdapter(db) if source == "wsc" else ReplayScholarAdapter(db)
    if mode == "fake":
        return FakeSourceAdapter(source)
    raise ValueError(f"Unknown adapter mode '{mode}' for source '{source}'")
