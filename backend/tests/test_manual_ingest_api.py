import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from app.api.routes.debug import get_match_artifact
from app.api.routes.admin import ingest_manual_match
from app.core.config import settings
from app.db.session import configure_engine, create_db_and_tables, get_engine
from app.main import create_application
from app.models import LineupEntry, Match, MatchEvent, MatchStat
from app.schemas.canonical_match import ArticleStatus
from app.schemas.canonical_match import CanonicalMatch
from app.services.analytics.build_match_artifact import build_and_save_match_artifact, load_saved_match_artifact
from app.services.ingestion.manual_ingest import ingest_finished_match


def build_player(
    shirt_number: int,
    player_name: str,
    position: str,
    minutes_played: int | None = None,
    is_captain: bool = False,
) -> dict:
    payload = {
        "player_name": player_name,
        "position": position,
        "shirt_number": shirt_number,
    }

    if minutes_played is not None:
        payload["minutes_played"] = minutes_played

    if is_captain:
        payload["is_captain"] = True

    return payload


@pytest.fixture
def temp_database(tmp_path: Path) -> Path:
    original_database_url = settings.database_url
    original_raw_data_dir = settings.raw_data_dir
    test_database_path = tmp_path / "processed" / "phase1-test.db"

    settings.database_url = f"sqlite:///{test_database_path}"
    settings.raw_data_dir = tmp_path / "raw"
    configure_engine(settings.database_url)
    create_db_and_tables()
    yield test_database_path

    settings.database_url = original_database_url
    settings.raw_data_dir = original_raw_data_dir
    configure_engine(settings.database_url)


def build_finished_match_payload(status: str = "finished") -> dict:
    return {
        "metadata": {
            "match_id": "epl-2026-ars-che-001",
            "provider": {"provider": "manual", "match_id": "fixture-001"},
            "status": status,
            "kickoff_time": datetime(2026, 3, 1, 17, 30, tzinfo=UTC).isoformat(),
            "competition": {
                "competition": "Premier League",
                "season": "2025-26",
                "matchday": 28,
            },
        },
        "home_team": {"name": "Arsenal", "short_name": "ARS"},
        "away_team": {"name": "Chelsea", "short_name": "CHE"},
        "score": {"home": 2, "away": 1},
        "lineups": {
            "home": {
                "manager_name": "Mikel Arteta",
                "starters": [
                    build_player(1, "Raya", "GK", 90),
                    build_player(5, "Piero Hincapie", "LB", 90),
                    build_player(2, "William Saliba", "CB", 90),
                    build_player(6, "Gabriel", "CB", 90),
                    build_player(12, "Jurrien Timber", "RB", 90),
                    build_player(41, "Rice", "CM", 75),
                    build_player(7, "Saka", "RW", 90, is_captain=True),
                    build_player(36, "Zubimendi", "CM", 90),
                    build_player(10, "Eze", "AM", 90),
                    build_player(19, "Trossard", "LW", 55),
                    build_player(14, "Gyokeres", "ST", 75),
                ],
                "bench": [
                    build_player(9, "Jesus", "FW"),
                    build_player(11, "Martinelli", "LW", 35),
                    build_player(16, "Norgaard", "CM", 15),
                    build_player(20, "Madueke", "RW"),
                    build_player(29, "Havertz", "AM", 15),
                    build_player(33, "Calafiori", "DF"),
                    build_player(49, "Lewis-Skelly", "MF"),
                    build_player(13, "Arrizabalaga", "GK"),
                    build_player(3, "Mosquera", "DF"),
                ],
            },
            "away": {
                "manager_name": "Liam Rosenior",
                "starters": [
                    build_player(1, "Robert Sanchez", "GK", 90),
                    build_player(21, "J. Hato", "LB", 74),
                    build_player(19, "M. Sarr", "CB", 89),
                    build_player(23, "T. Chalobah", "CB", 90),
                    build_player(24, "R. James", "RB", 90, is_captain=True),
                    build_player(17, "Andrey Santos", "CM", 74),
                    build_player(10, "C. Palmer", "AM", 85),
                    build_player(25, "M. Caicedo", "CM", 90),
                    build_player(8, "E. Fernandez", "CM", 85),
                    build_player(7, "Pedro Neto", "RW", 90),
                    build_player(20, "Joao Pedro", "ST", 90),
                ],
                "bench": [
                    build_player(5, "B. Badiashile", "CB"),
                    build_player(9, "L. Delap", "FW", 5),
                    build_player(27, "M. Gusto", "RB", 16),
                    build_player(34, "J. Acheampong", "DF"),
                    build_player(38, "Marc Guiu", "FW"),
                    build_player(45, "R. Lavia", "MF", 16),
                    build_player(49, "A. Garnacho", "FW", 5),
                    build_player(12, "F. Jorgensen", "GK"),
                    build_player(4, "T. Adarabioyo", "CB", 1),
                ],
            },
        },
        "stats": [
            {"stat_key": "possession", "home_value": 58, "away_value": 42, "unit": "percent"},
            {"stat_key": "shots", "home_value": 15, "away_value": 9},
        ],
        "events": [
            {
                "minute": 20,
                "event_type": "goal",
                "team_side": "home",
                "team_name": "Arsenal",
                "player_name": "William Saliba",
                "description": "Saliba scored from a corner.",
            },
            {
                "minute": 45,
                "event_type": "own_goal",
                "team_side": "home",
                "team_name": "Arsenal",
                "player_name": "Piero Hincapie",
                "description": "Hincapie turned a corner into his own net to level the match.",
            },
            {
                "minute": 65,
                "event_type": "goal",
                "team_side": "home",
                "team_name": "Arsenal",
                "player_name": "Jurrien Timber",
                "description": "Timber scored from a corner to restore Arsenal's lead.",
            },
            {
                "minute": 70,
                "event_type": "red_card",
                "team_side": "away",
                "team_name": "Chelsea",
                "player_name": "Pedro Neto",
                "description": "Pedro Neto was sent off for a bad tackle.",
            },
        ],
    }


def test_manual_ingest_persists_finished_match(temp_database: Path) -> None:
    canonical_match = CanonicalMatch.model_validate(build_finished_match_payload())

    with Session(get_engine()) as session:
        result = ingest_finished_match(session, canonical_match)

    assert result.match_id == "epl-2026-ars-che-001"
    assert result.events_ingested == 4
    assert Path(result.raw_payload_path).exists()

    with Session(get_engine()) as session:
        stored_match = session.get(Match, "epl-2026-ars-che-001")
        stored_events = session.exec(
            select(MatchEvent).where(MatchEvent.match_id == "epl-2026-ars-che-001")
        ).all()
        stored_stats = session.exec(
            select(MatchStat).where(MatchStat.match_id == "epl-2026-ars-che-001")
        ).all()
        stored_lineups = session.exec(
            select(LineupEntry).where(LineupEntry.match_id == "epl-2026-ars-che-001")
        ).all()

    assert stored_match is not None
    assert stored_match.home_team == "Arsenal"
    assert stored_match.home_manager == "Mikel Arteta"
    assert stored_match.away_manager == "Liam Rosenior"
    assert len(stored_events) == 4
    assert stored_events[0].event_type.value == "goal"
    assert stored_events[1].event_type.value == "own_goal"
    assert stored_events[3].event_type.value == "red_card"
    assert len(stored_stats) == 2
    assert stored_stats[0].value_type == "int"
    assert len(stored_lineups) == 40
    assert len([player for player in stored_lineups if player.is_starting]) == 22


def test_admin_route_rejects_non_finished_matches(temp_database: Path) -> None:
    canonical_match = CanonicalMatch.model_validate(build_finished_match_payload(status="scheduled"))

    with Session(get_engine()) as session:
        with pytest.raises(HTTPException) as exc_info:
            ingest_manual_match(canonical_match, session)

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "manual ingest only accepts matches with status 'finished'"


def test_build_match_artifact_from_ingested_match(temp_database: Path) -> None:
    canonical_match = CanonicalMatch.model_validate(build_finished_match_payload())

    with Session(get_engine()) as session:
        ingest_finished_match(session, canonical_match)

    with Session(get_engine()) as session:
        artifact = build_and_save_match_artifact(session, canonical_match.metadata.match_id)

    saved_artifact = load_saved_match_artifact(canonical_match.metadata.match_id)

    with Session(get_engine()) as session:
        stored_match = session.get(Match, canonical_match.metadata.match_id)

    assert artifact.score.home == 2
    assert artifact.score.away == 1
    assert artifact.derived.top_performers == ["William Saliba", "Jurrien Timber"]
    assert len(artifact.timeline) == 4
    assert "score_progression" in artifact.chart_data
    assert saved_artifact.match_id == canonical_match.metadata.match_id
    assert stored_match is not None
    assert stored_match.article_status == ArticleStatus.ARTIFACT_READY


def test_debug_route_returns_saved_artifact(temp_database: Path) -> None:
    canonical_match = CanonicalMatch.model_validate(build_finished_match_payload())

    with Session(get_engine()) as session:
        ingest_finished_match(session, canonical_match)
        build_and_save_match_artifact(session, canonical_match.metadata.match_id)

    with Session(get_engine()) as session:
        artifact = get_match_artifact(canonical_match.metadata.match_id, session)

    assert artifact.match_id == canonical_match.metadata.match_id
    assert artifact.timeline[1].event_type.value == "own_goal"


def test_build_match_artifact_falls_back_when_raw_payload_is_legacy_shape(temp_database: Path) -> None:
    canonical_match = CanonicalMatch.model_validate(build_finished_match_payload())

    with Session(get_engine()) as session:
        result = ingest_finished_match(session, canonical_match)

    Path(result.raw_payload_path).write_text(
        json.dumps(
            {
                **build_finished_match_payload(),
                "lineups": {
                    "home": [player.model_dump() for player in canonical_match.lineups.home.starters],
                    "away": [player.model_dump() for player in canonical_match.lineups.away.starters],
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    with Session(get_engine()) as session:
        artifact = build_and_save_match_artifact(session, canonical_match.metadata.match_id)

    assert artifact.lineups.home.manager_name == "Mikel Arteta"
    assert len(artifact.lineups.home.starters) == 11


def test_application_registers_manual_ingest_route(temp_database: Path) -> None:
    app = create_application()
    paths = {route.path for route in app.routes}

    assert "/api/admin/ingest/manual" in paths
    assert "/api/admin/artifact/{match_id}" in paths
    assert "/api/debug/artifact/{match_id}" in paths
