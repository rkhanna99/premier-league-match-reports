from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete
from sqlmodel import Session

from app.core.config import settings
from app.models import LineupEntry, Match, MatchEvent, MatchStat
from app.schemas.canonical_match import CanonicalMatch, MatchStatus, TeamSide
from app.schemas.ingestion import ManualIngestResult


def _detect_value_type(value: int | float | str) -> str:
    if isinstance(value, bool):
        return "string"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    return "string"


def _save_raw_payload(canonical_match: CanonicalMatch) -> str:
    target_dir = settings.raw_data_dir / "manual"
    target_dir.mkdir(parents=True, exist_ok=True)

    target_path = target_dir / f"{canonical_match.metadata.match_id}.json"
    target_path.write_text(canonical_match.model_dump_json(indent=2), encoding="utf-8")
    return str(target_path)


def _replace_related_rows(session: Session, canonical_match: CanonicalMatch) -> None:
    match_id = canonical_match.metadata.match_id

    session.exec(delete(MatchEvent).where(MatchEvent.match_id == match_id))
    session.exec(delete(MatchStat).where(MatchStat.match_id == match_id))
    session.exec(delete(LineupEntry).where(LineupEntry.match_id == match_id))

    for event in canonical_match.events:
        session.add(
            MatchEvent(
                match_id=match_id,
                minute=event.minute,
                stoppage_minute=event.stoppage_minute,
                sort_order=event.sort_order,
                event_type=event.event_type,
                team_side=event.team_side,
                team_name=event.team_name,
                player_name=event.player_name,
                secondary_player_name=event.secondary_player_name,
                description=event.description,
                raw_description=event.raw_description,
            )
        )

    for stat in canonical_match.stats:
        session.add(
            MatchStat(
                match_id=match_id,
                stat_key=stat.stat_key,
                display_name=stat.display_name,
                home_value=str(stat.home_value),
                away_value=str(stat.away_value),
                unit=stat.unit,
                value_type=_detect_value_type(stat.home_value),
            )
        )

    lineup_groups = (
        (TeamSide.HOME, canonical_match.lineups.home),
        (TeamSide.AWAY, canonical_match.lineups.away),
    )

    for team_side, team_lineup in lineup_groups:
        for player in team_lineup.starters + team_lineup.bench:
            session.add(
                LineupEntry(
                    match_id=match_id,
                    team_side=team_side,
                    player_id=player.player_id,
                    player_name=player.player_name,
                    position=player.position,
                    shirt_number=player.shirt_number,
                    is_starting=player.is_starting,
                    is_captain=player.is_captain,
                    minutes_played=player.minutes_played,
                )
            )


def ingest_finished_match(session: Session, canonical_match: CanonicalMatch) -> ManualIngestResult:
    if canonical_match.metadata.status != MatchStatus.FINISHED:
        raise ValueError("manual ingest only accepts matches with status 'finished'")

    raw_payload_path = _save_raw_payload(canonical_match)
    match_id = canonical_match.metadata.match_id
    existing_match = session.get(Match, match_id)
    provider_match_id = canonical_match.metadata.provider.match_id if canonical_match.metadata.provider else None

    if existing_match is None:
        existing_match = Match(
            id=match_id,
            provider_match_id=provider_match_id,
            competition=canonical_match.metadata.competition.competition,
            season=canonical_match.metadata.competition.season,
            kickoff_time=canonical_match.metadata.kickoff_time,
            status=canonical_match.metadata.status,
            home_team=canonical_match.home_team.name,
            away_team=canonical_match.away_team.name,
            home_manager=canonical_match.lineups.home.manager_name,
            away_manager=canonical_match.lineups.away.manager_name,
            home_score=canonical_match.score.home,
            away_score=canonical_match.score.away,
            raw_payload_path=raw_payload_path,
        )
        session.add(existing_match)
    else:
        existing_match.provider_match_id = provider_match_id
        existing_match.competition = canonical_match.metadata.competition.competition
        existing_match.season = canonical_match.metadata.competition.season
        existing_match.kickoff_time = canonical_match.metadata.kickoff_time
        existing_match.status = canonical_match.metadata.status
        existing_match.home_team = canonical_match.home_team.name
        existing_match.away_team = canonical_match.away_team.name
        existing_match.home_manager = canonical_match.lineups.home.manager_name
        existing_match.away_manager = canonical_match.lineups.away.manager_name
        existing_match.home_score = canonical_match.score.home
        existing_match.away_score = canonical_match.score.away
        existing_match.raw_payload_path = raw_payload_path
        existing_match.updated_at = datetime.now(UTC)

    session.flush()
    _replace_related_rows(session, canonical_match)
    session.commit()

    lineup_count = (
        len(canonical_match.lineups.home.starters)
        + len(canonical_match.lineups.home.bench)
        + len(canonical_match.lineups.away.starters)
        + len(canonical_match.lineups.away.bench)
    )
    return ManualIngestResult(
        match_id=match_id,
        status=canonical_match.metadata.status,
        home_team=canonical_match.home_team.name,
        away_team=canonical_match.away_team.name,
        score=canonical_match.score,
        stats_ingested=len(canonical_match.stats),
        events_ingested=len(canonical_match.events),
        lineup_entries_ingested=lineup_count,
        raw_payload_path=raw_payload_path,
    )
