import sys
from datetime import UTC, date, datetime
from pathlib import Path

# Allow direct execution via `python3 backend/tests/test_canonical_match_schema.py`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.article import GeneratedArticlePayload
from app.schemas.canonical_match import (
    ArtifactStat,
    CanonicalMatch,
    CompetitionContext,
    LineupPlayer,
    MatchArtifact,
    MatchDerivedData,
    MatchEventType,
    MatchLineups,
    MatchMetadata,
    MatchStat,
    MatchStatus,
    ProviderReference,
    Scoreline,
    TeamIdentity,
    TeamSide,
    TimelineEvent,
)


def test_canonical_match_accepts_valid_payload() -> None:
    match = CanonicalMatch(
        metadata=MatchMetadata(
            match_id="epl-2026-ars-che-001",
            provider=ProviderReference(provider="manual", match_id="12345"),
            status=MatchStatus.FINISHED,
            kickoff_time=datetime(2026, 3, 1, 17, 30, tzinfo=UTC),
            competition=CompetitionContext(
                competition="Premier League",
                season="2025-26",
                matchday=28,
            ),
        ),
        home_team=TeamIdentity(name="Arsenal", short_name="ARS"),
        away_team=TeamIdentity(name="Chelsea", short_name="CHE"),
        score=Scoreline(home=2, away=1),
        lineups=MatchLineups(
            home=[LineupPlayer(player_name="Bukayo Saka", position="RW", shirt_number=7)],
            away=[LineupPlayer(player_name="Cole Palmer", position="AM", shirt_number=20)],
        ),
        stats=[
            MatchStat(stat_key="possession", home_value=58, away_value=42, unit="percent"),
            MatchStat(stat_key="shots", home_value=15, away_value=9),
        ],
        events=[
            TimelineEvent(
                minute=67,
                event_type=MatchEventType.YELLOW_CARD,
                team_side=TeamSide.AWAY,
                player_name="Enzo Fernandez",
            ),
            TimelineEvent(
                minute=14,
                event_type=MatchEventType.GOAL,
                team_side=TeamSide.HOME,
                player_name="Bukayo Saka",
            ),
        ],
    )

    assert match.events[0].minute == 14
    assert match.metadata.competition.competition == "Premier League"


def test_match_artifact_captures_generation_boundary() -> None:
    artifact = MatchArtifact(
        match_id="epl-2026-ars-che-001",
        competition="Premier League",
        season="2025-26",
        date=date(2026, 3, 1),
        status=MatchStatus.FINISHED,
        home_team="Arsenal",
        away_team="Chelsea",
        score=Scoreline(home=2, away=1),
        stats={"shots": ArtifactStat(home=15, away=9)},
        derived=MatchDerivedData(
            momentum_summary="Arsenal controlled the middle third after halftime.",
            key_turning_points=["Saka opened the scoring in the 14th minute."],
            top_performers=["Bukayo Saka"],
        ),
    )

    assert artifact.stats["shots"].home == 15
    assert artifact.derived.top_performers == ["Bukayo Saka"]


def test_generated_article_requires_unique_section_titles() -> None:
    payload = GeneratedArticlePayload(
        headline="Arsenal edge Chelsea 2-1 at the Emirates",
        dek="Bukayo Saka set the tone early for Arsenal.",
        summary="Arsenal held off Chelsea after taking an early lead.",
        sections=[
            {"title": "Early Breakthrough", "content": "Saka scored in the 14th minute."},
            {"title": "Chelsea Response", "content": "Chelsea pushed after halftime."},
        ],
    )

    assert len(payload.sections) == 2


if __name__ == "__main__":
    try:
        import pytest
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "pytest is not installed. Install backend dev dependencies and rerun this file."
        ) from exc

    raise SystemExit(pytest.main([__file__]))
