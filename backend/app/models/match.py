from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, Column, Text
from sqlmodel import Field, SQLModel

from app.schemas.canonical_match import ArticleStatus, MatchEventType, MatchStatus, TeamSide


class Match(SQLModel, table=True):
    __tablename__ = "matches"

    id: str = Field(primary_key=True)
    provider_match_id: str | None = Field(default=None, index=True)
    competition: str
    season: str
    kickoff_time: datetime = Field(index=True)
    status: MatchStatus = Field(default=MatchStatus.SCHEDULED, index=True)
    home_team: str
    away_team: str
    home_manager: str | None = None
    away_manager: str | None = None
    home_score: int = Field(default=0, ge=0)
    away_score: int = Field(default=0, ge=0)
    raw_payload_path: str | None = None
    article_status: ArticleStatus = Field(default=ArticleStatus.PENDING, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), nullable=False)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC), nullable=False)


class MatchEvent(SQLModel, table=True):
    __tablename__ = "match_events"

    id: int | None = Field(default=None, primary_key=True)
    match_id: str = Field(foreign_key="matches.id", index=True)
    minute: int = Field(ge=0, le=130)
    stoppage_minute: int | None = Field(default=None, ge=1, le=30)
    sort_order: int = Field(default=0, ge=0)
    event_type: MatchEventType = Field(index=True)
    team_side: TeamSide | None = Field(default=None, index=True)
    team_name: str | None = None
    player_name: str | None = None
    secondary_player_name: str | None = None
    description: str | None = Field(default=None, sa_column=Column(Text))
    raw_description: str | None = Field(default=None, sa_column=Column(Text))


class MatchStat(SQLModel, table=True):
    __tablename__ = "match_stats"

    id: int | None = Field(default=None, primary_key=True)
    match_id: str = Field(foreign_key="matches.id", index=True)
    stat_key: str = Field(index=True)
    display_name: str | None = None
    home_value: str
    away_value: str
    unit: str | None = None
    value_type: str = Field(default="string")


class LineupEntry(SQLModel, table=True):
    __tablename__ = "lineups"

    id: int | None = Field(default=None, primary_key=True)
    match_id: str = Field(foreign_key="matches.id", index=True)
    team_side: TeamSide = Field(index=True)
    player_id: str | None = None
    player_name: str
    position: str | None = None
    shirt_number: int | None = Field(default=None, ge=1, le=99)
    is_starting: bool = Field(default=True)
    is_captain: bool = Field(default=False)
    minutes_played: int | None = Field(default=None, ge=0, le=130)


class GeneratedArticle(SQLModel, table=True):
    __tablename__ = "generated_articles"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    match_id: str = Field(foreign_key="matches.id", index=True)
    slug: str = Field(index=True, unique=True)
    headline: str
    dek: str
    summary: str = Field(sa_column=Column(Text, nullable=False))
    body_markdown: str = Field(sa_column=Column(Text, nullable=False))
    artifact_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    render_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    published_at: datetime | None = None
    llm_model: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), nullable=False)
