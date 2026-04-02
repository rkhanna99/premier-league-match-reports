from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class MatchStatus(str, Enum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    FINISHED = "finished"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"


class ArticleStatus(str, Enum):
    PENDING = "pending"
    ARTIFACT_READY = "artifact_ready"
    GENERATED = "generated"
    PUBLISHED = "published"
    FAILED = "failed"


class TeamSide(str, Enum):
    HOME = "home"
    AWAY = "away"


class MatchEventType(str, Enum):
    KICKOFF = "kickoff"
    GOAL = "goal"
    OWN_GOAL = "own_goal"
    PENALTY_GOAL = "penalty_goal"
    MISSED_PENALTY = "missed_penalty"
    YELLOW_CARD = "yellow_card"
    RED_CARD = "red_card"
    SUBSTITUTION = "substitution"
    HALF_TIME = "half_time"
    SECOND_HALF_START = "second_half_start"
    FULL_TIME = "full_time"
    VAR = "var"
    INJURY = "injury"
    SAVE = "save"
    BIG_CHANCE = "big_chance"
    OTHER = "other"


class ProviderReference(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    provider: str = Field(min_length=1)
    match_id: str = Field(min_length=1)
    raw_payload_path: str | None = None


class TeamIdentity(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1)
    short_name: str | None = None
    slug: str | None = None


class Scoreline(BaseModel):
    home: int = Field(ge=0)
    away: int = Field(ge=0)


class MatchVenue(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = None
    city: str | None = None


class CompetitionContext(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    competition: str = Field(min_length=1)
    season: str = Field(min_length=1)
    stage: str | None = None
    round_name: str | None = None
    matchday: int | None = Field(default=None, ge=1)


class MatchMetadata(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    match_id: str = Field(min_length=1)
    provider: ProviderReference | None = None
    status: MatchStatus
    kickoff_time: datetime
    competition: CompetitionContext
    venue: MatchVenue | None = None
    referee: str | None = None
    attendance: int | None = Field(default=None, ge=0)


class LineupPlayer(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    player_id: str | None = None
    player_name: str = Field(min_length=1)
    position: str | None = None
    shirt_number: int | None = Field(default=None, ge=1, le=99)
    is_starting: bool = True
    is_captain: bool = False
    minutes_played: int | None = Field(default=None, ge=0, le=130)


class TeamLineup(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    manager_name: str = Field(min_length=1)
    starters: list[LineupPlayer] = Field(default_factory=list)
    bench: list[LineupPlayer] = Field(default_factory=list)

    @model_validator(mode="after")
    def normalize_team_lineup(self) -> "TeamLineup":
        self.starters = [player.model_copy(update={"is_starting": True}) for player in self.starters]
        self.bench = [player.model_copy(update={"is_starting": False}) for player in self.bench]

        player_names = [player.player_name.casefold() for player in self.starters + self.bench]
        if len(player_names) != len(set(player_names)):
            raise ValueError("team lineup players must be unique across starters and bench")

        return self


class MatchLineups(BaseModel):
    home: TeamLineup
    away: TeamLineup


def _validate_finished_match_lineups(lineups: MatchLineups) -> None:
    if len(lineups.home.starters) < 11:
        raise ValueError("finished matches require at least 11 home starters")

    if len(lineups.away.starters) < 11:
        raise ValueError("finished matches require at least 11 away starters")


class MatchStat(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    stat_key: str = Field(min_length=1)
    display_name: str | None = None
    home_value: int | float | str
    away_value: int | float | str
    unit: str | None = None


class TimelineEvent(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    minute: int = Field(ge=0, le=130)
    stoppage_minute: int | None = Field(default=None, ge=1, le=30)
    sort_order: int = Field(default=0, ge=0)
    event_type: MatchEventType
    team_side: TeamSide | None = None
    team_name: str | None = None
    player_name: str | None = None
    secondary_player_name: str | None = None
    description: str | None = None
    raw_description: str | None = None


class CanonicalMatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    metadata: MatchMetadata
    home_team: TeamIdentity
    away_team: TeamIdentity
    score: Scoreline
    lineups: MatchLineups
    stats: list[MatchStat] = Field(default_factory=list)
    events: list[TimelineEvent] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @field_validator("events")
    @classmethod
    def sort_events(cls, events: list[TimelineEvent]) -> list[TimelineEvent]:
        return sorted(
            events,
            key=lambda event: (event.minute, event.stoppage_minute or 0, event.sort_order),
        )

    @model_validator(mode="after")
    def validate_match(self) -> "CanonicalMatch":
        if self.home_team.name.casefold() == self.away_team.name.casefold():
            raise ValueError("home and away teams must be different")

        stat_keys = [stat.stat_key.casefold() for stat in self.stats]
        if len(stat_keys) != len(set(stat_keys)):
            raise ValueError("stat keys must be unique within a match")

        if self.metadata.status == MatchStatus.FINISHED:
            _validate_finished_match_lineups(self.lineups)

        return self

    # Define a logging method for the CanonicalMatch model
    def log_summary(self) -> str:
        return (
            f"Match {self.metadata.match_id}: {self.home_team.name} vs {self.away_team.name} "
            f"on {self.metadata.kickoff_time.isoformat()} - Status: {self.metadata.status}"
        )

class ArtifactStat(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    home: int | float | str
    away: int | float | str
    unit: str | None = None


class DerivedFact(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    label: str = Field(min_length=1)
    value: int | float | str
    team_side: TeamSide | None = None
    player_name: str | None = None


class ArtifactChartDatum(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    x: int | float | str
    y: int | float | str
    label: str | None = None
    team_side: TeamSide | None = None


class MatchDerivedData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    momentum_summary: str | None = None
    key_turning_points: list[str] = Field(default_factory=list)
    top_performers: list[str] = Field(default_factory=list)
    notable_facts: list[str] = Field(default_factory=list)
    metrics: list[DerivedFact] = Field(default_factory=list)


class MatchArtifact(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    match_id: str = Field(min_length=1)
    competition: str = Field(min_length=1)
    season: str = Field(min_length=1)
    date: date
    status: MatchStatus
    home_team: str = Field(min_length=1)
    away_team: str = Field(min_length=1)
    score: Scoreline
    lineups: MatchLineups
    stats: dict[str, ArtifactStat] = Field(default_factory=dict)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    derived: MatchDerivedData = Field(default_factory=MatchDerivedData)
    chart_data: dict[str, list[ArtifactChartDatum]] = Field(default_factory=dict)

    @field_validator("timeline")
    @classmethod
    def sort_timeline(cls, events: list[TimelineEvent]) -> list[TimelineEvent]:
        return sorted(
            events,
            key=lambda event: (event.minute, event.stoppage_minute or 0, event.sort_order),
        )

    @model_validator(mode="after")
    def validate_artifact(self) -> "MatchArtifact":
        if self.home_team.casefold() == self.away_team.casefold():
            raise ValueError("home and away teams must be different")

        if self.status == MatchStatus.FINISHED:
            _validate_finished_match_lineups(self.lineups)

        return self
    
    # Define a logging method for the MatchArtifact model
    def log_summary(self) -> str:
        return (
            f"Artifact for Match {self.match_id}: {self.home_team} vs {self.away_team} "
            f"on {self.date.isoformat()} - Status: {self.status}"
        )
