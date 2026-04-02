"""Provider-specific ingestion code belongs here."""

from app.services.ingestion.manual_ingest import ingest_finished_match

__all__ = ["ingest_finished_match"]
