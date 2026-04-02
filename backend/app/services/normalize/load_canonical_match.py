from __future__ import annotations

from pathlib import Path

from pydantic import ValidationError
from sqlmodel import Session, select

from app.models import LineupEntry, Match, MatchEvent as MatchEventRecord, MatchStat as MatchStatRecord
from app.schemas.canonical_match import (
    CanonicalMatch,
    CompetitionContext,
    LineupPlayer,
    MatchLineups,
    MatchMetadata,
    MatchStat,
    ProviderReference,
    Scoreline,
    TeamIdentity,
    TeamLineup,
    TeamSide,
    TimelineEvent,
)


def _parse_stat_value(value: str, value_type: str) -> int | float | str:
    if value_type == "int":
        return int(value)

    if value_type == "float":
        return float(value)

    return value


def _load_from_raw_payload(match_record: Match) -> CanonicalMatch | None:
    if not match_record.raw_payload_path:
        return None

    raw_payload_path = Path(match_record.raw_payload_path)
    if not raw_payload_path.exists():
        return None

    try:
        return CanonicalMatch.model_validate_json(raw_payload_path.read_text(encoding="utf-8"))
    except ValidationError:
        # Older raw payloads may not match the current canonical schema.
        # In that case, rebuild the canonical object from normalized SQLite rows.
        return None


def _build_team_lineup(
    entries: list[LineupEntry],
    manager_name: str | None,
    fallback_team_name: str,
) -> TeamLineup:
    starters: list[LineupPlayer] = []
    bench: list[LineupPlayer] = []

    sorted_entries = sorted(
        entries,
        key=lambda entry: (not entry.is_starting, entry.shirt_number or 999, entry.player_name.casefold()),
    )

    for entry in sorted_entries:
        player = LineupPlayer(
            player_id=entry.player_id,
            player_name=entry.player_name,
            position=entry.position,
            shirt_number=entry.shirt_number,
            is_starting=entry.is_starting,
            is_captain=entry.is_captain,
            minutes_played=entry.minutes_played,
        )

        if entry.is_starting:
            starters.append(player)
        else:
            bench.append(player)

    return TeamLineup(
        manager_name=manager_name or f"{fallback_team_name} manager unavailable",
        starters=starters,
        bench=bench,
    )


def load_canonical_match(session: Session, match_id: str) -> CanonicalMatch:
    match_record = session.get(Match, match_id)
    if match_record is None:
        raise ValueError(f"match '{match_id}' was not found")

    canonical_from_raw = _load_from_raw_payload(match_record)
    if canonical_from_raw is not None:
        return canonical_from_raw

    event_records = session.exec(
        select(MatchEventRecord)
        .where(MatchEventRecord.match_id == match_id)
        .order_by(
            MatchEventRecord.minute,
            MatchEventRecord.stoppage_minute,
            MatchEventRecord.sort_order,
            MatchEventRecord.id,
        )
    ).all()
    stat_records = session.exec(
        select(MatchStatRecord)
        .where(MatchStatRecord.match_id == match_id)
        .order_by(MatchStatRecord.id)
    ).all()
    lineup_records = session.exec(
        select(LineupEntry)
        .where(LineupEntry.match_id == match_id)
        .order_by(LineupEntry.team_side, LineupEntry.is_starting.desc(), LineupEntry.shirt_number, LineupEntry.id)
    ).all()

    home_entries = [entry for entry in lineup_records if entry.team_side == TeamSide.HOME]
    away_entries = [entry for entry in lineup_records if entry.team_side == TeamSide.AWAY]

    provider_reference = None
    if match_record.provider_match_id:
        provider_name = "manual" if match_record.raw_payload_path and "/manual/" in match_record.raw_payload_path else "unknown"
        provider_reference = ProviderReference(provider=provider_name, match_id=match_record.provider_match_id)

    try:
        return CanonicalMatch(
            metadata=MatchMetadata(
                match_id=match_record.id,
                provider=provider_reference,
                status=match_record.status,
                kickoff_time=match_record.kickoff_time,
                competition=CompetitionContext(
                    competition=match_record.competition,
                    season=match_record.season,
                ),
            ),
            home_team=TeamIdentity(name=match_record.home_team),
            away_team=TeamIdentity(name=match_record.away_team),
            score=Scoreline(home=match_record.home_score, away=match_record.away_score),
            lineups=MatchLineups(
                home=_build_team_lineup(home_entries, match_record.home_manager, match_record.home_team),
                away=_build_team_lineup(away_entries, match_record.away_manager, match_record.away_team),
            ),
            stats=[
                MatchStat(
                    stat_key=record.stat_key,
                    display_name=record.display_name,
                    home_value=_parse_stat_value(record.home_value, record.value_type),
                    away_value=_parse_stat_value(record.away_value, record.value_type),
                    unit=record.unit,
                )
                for record in stat_records
            ],
            events=[
                TimelineEvent(
                    minute=record.minute,
                    stoppage_minute=record.stoppage_minute,
                    sort_order=record.sort_order,
                    event_type=record.event_type,
                    team_side=record.team_side,
                    team_name=record.team_name,
                    player_name=record.player_name,
                    secondary_player_name=record.secondary_player_name,
                    description=record.description,
                    raw_description=record.raw_description,
                )
                for record in event_records
            ],
        )
    except ValidationError as exc:
        raise ValueError(
            f"match '{match_id}' is missing required canonical data in SQLite; "
            "re-ingest it with the current manual payload before building the artifact"
        ) from exc
