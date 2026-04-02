from pydantic import BaseModel, ConfigDict

from app.schemas.canonical_match import MatchStatus, Scoreline


class ManualIngestResult(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    match_id: str
    status: MatchStatus
    home_team: str
    away_team: str
    score: Scoreline
    stats_ingested: int
    events_ingested: int
    lineup_entries_ingested: int
    raw_payload_path: str

