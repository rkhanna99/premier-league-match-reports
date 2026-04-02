from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session

from app.core.config import settings
from app.models import Match
from app.schemas.canonical_match import (
    ArtifactChartDatum,
    ArtifactStat,
    ArticleStatus,
    CanonicalMatch,
    DerivedFact,
    MatchArtifact,
    MatchDerivedData,
    MatchEventType,
    TeamSide,
    TimelineEvent,
)
from app.services.normalize.load_canonical_match import load_canonical_match


GOAL_EVENT_TYPES = {MatchEventType.GOAL, MatchEventType.PENALTY_GOAL, MatchEventType.OWN_GOAL}
CARD_EVENT_TYPES = {MatchEventType.YELLOW_CARD, MatchEventType.RED_CARD}


def _artifact_path(match_id: str) -> Path:
    target_dir = settings.processed_data_dir / "artifacts"
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / f"{match_id}.json"


def _minute_label(event: TimelineEvent) -> str:
    if event.stoppage_minute is None:
        return str(event.minute)
    return f"{event.minute}+{event.stoppage_minute}"


def _credited_team_side(event: TimelineEvent) -> TeamSide | None:
    if event.team_side is None:
        return None

    if event.event_type != MatchEventType.OWN_GOAL:
        return event.team_side

    return TeamSide.AWAY if event.team_side == TeamSide.HOME else TeamSide.HOME


def _credited_team_name(canonical_match: CanonicalMatch, event: TimelineEvent) -> str | None:
    credited_side = _credited_team_side(event)
    if credited_side == TeamSide.HOME:
        return canonical_match.home_team.name
    if credited_side == TeamSide.AWAY:
        return canonical_match.away_team.name
    return event.team_name


def _build_stats(canonical_match: CanonicalMatch) -> dict[str, ArtifactStat]:
    return {
        stat.stat_key: ArtifactStat(
            home=stat.home_value,
            away=stat.away_value,
            unit=stat.unit,
        )
        for stat in canonical_match.stats
    }


def _build_top_performers(canonical_match: CanonicalMatch) -> list[str]:
    contributions: Counter[str] = Counter()

    for event in canonical_match.events:
        if event.event_type in {MatchEventType.GOAL, MatchEventType.PENALTY_GOAL} and event.player_name:
            contributions[event.player_name] += 1

    return [player for player, _ in contributions.most_common(3)]


def _build_key_turning_points(canonical_match: CanonicalMatch) -> list[str]:
    turning_points: list[str] = []

    for event in canonical_match.events:
        if event.event_type not in GOAL_EVENT_TYPES | {MatchEventType.RED_CARD}:
            continue

        team_name = _credited_team_name(canonical_match, event)
        if event.description:
            turning_points.append(f"{_minute_label(event)}': {event.description}")
        elif event.player_name and team_name:
            turning_points.append(
                f"{_minute_label(event)}': {event.player_name} recorded a {event.event_type.value} for {team_name}."
            )

    return turning_points[:5]


def _build_notable_facts(canonical_match: CanonicalMatch) -> list[str]:
    facts: list[str] = []
    corner_goals = sum(
        1
        for event in canonical_match.events
        if event.event_type in GOAL_EVENT_TYPES and event.description and "corner" in event.description.casefold()
    )
    red_cards = [event for event in canonical_match.events if event.event_type == MatchEventType.RED_CARD]

    if corner_goals:
        facts.append(f"{canonical_match.home_team.name} scored {corner_goals} times from corner situations.")

    for red_card in red_cards:
        if red_card.player_name and red_card.team_name:
            facts.append(f"{red_card.team_name} finished with 10 men after {red_card.player_name} was sent off.")

    return facts


def _build_momentum_summary(canonical_match: CanonicalMatch) -> str | None:
    goal_events = [event for event in canonical_match.events if event.event_type in GOAL_EVENT_TYPES]
    red_cards = [event for event in canonical_match.events if event.event_type == MatchEventType.RED_CARD]

    if not goal_events and not red_cards:
        return None

    summary_parts: list[str] = []

    if goal_events:
        opener = goal_events[0]
        opener_team = _credited_team_name(canonical_match, opener)
        if opener_team:
            summary_parts.append(f"{opener_team} opened the scoring in the {_minute_label(opener)}th minute.")

        if len(goal_events) > 1:
            winning_goal = goal_events[-1]
            winning_team = _credited_team_name(canonical_match, winning_goal)
            if winning_team:
                summary_parts.append(
                    f"{winning_team} regained control with the decisive goal in the {_minute_label(winning_goal)}th minute."
                )

    if red_cards:
        card = red_cards[-1]
        if card.team_name and card.player_name:
            summary_parts.append(
                f"{card.team_name} were reduced to 10 men when {card.player_name} was sent off in the {_minute_label(card)}th minute."
            )

    return " ".join(summary_parts)


def _build_metrics(canonical_match: CanonicalMatch) -> list[DerivedFact]:
    home_bench_size = len(canonical_match.lineups.home.bench)
    away_bench_size = len(canonical_match.lineups.away.bench)
    home_red_cards = sum(
        1
        for event in canonical_match.events
        if event.event_type == MatchEventType.RED_CARD and event.team_side == TeamSide.HOME
    )
    away_red_cards = sum(
        1
        for event in canonical_match.events
        if event.event_type == MatchEventType.RED_CARD and event.team_side == TeamSide.AWAY
    )

    return [
        DerivedFact(label="Home manager", value=canonical_match.lineups.home.manager_name, team_side=TeamSide.HOME),
        DerivedFact(label="Away manager", value=canonical_match.lineups.away.manager_name, team_side=TeamSide.AWAY),
        DerivedFact(label="Bench size", value=home_bench_size, team_side=TeamSide.HOME),
        DerivedFact(label="Bench size", value=away_bench_size, team_side=TeamSide.AWAY),
        DerivedFact(label="Red cards", value=home_red_cards, team_side=TeamSide.HOME),
        DerivedFact(label="Red cards", value=away_red_cards, team_side=TeamSide.AWAY),
    ]


def _numeric_stat_points(canonical_match: CanonicalMatch) -> list[ArtifactChartDatum]:
    chart_points: list[ArtifactChartDatum] = []

    for stat in canonical_match.stats:
        if isinstance(stat.home_value, (int, float)):
            chart_points.append(
                ArtifactChartDatum(
                    x=stat.display_name or stat.stat_key,
                    y=stat.home_value,
                    team_side=TeamSide.HOME,
                )
            )

        if isinstance(stat.away_value, (int, float)):
            chart_points.append(
                ArtifactChartDatum(
                    x=stat.display_name or stat.stat_key,
                    y=stat.away_value,
                    team_side=TeamSide.AWAY,
                )
            )

    return chart_points


def _score_progression(canonical_match: CanonicalMatch) -> list[ArtifactChartDatum]:
    home_goals = 0
    away_goals = 0
    points: list[ArtifactChartDatum] = []

    for event in canonical_match.events:
        if event.event_type not in GOAL_EVENT_TYPES:
            continue

        credited_side = _credited_team_side(event)
        if credited_side == TeamSide.HOME:
            home_goals += 1
        elif credited_side == TeamSide.AWAY:
            away_goals += 1

        score_label = f"{home_goals}-{away_goals}"
        points.append(
            ArtifactChartDatum(
                x=_minute_label(event),
                y=home_goals,
                team_side=TeamSide.HOME,
                label=score_label,
            )
        )
        points.append(
            ArtifactChartDatum(
                x=_minute_label(event),
                y=away_goals,
                team_side=TeamSide.AWAY,
                label=score_label,
            )
        )

    return points


def _discipline_timeline(canonical_match: CanonicalMatch) -> list[ArtifactChartDatum]:
    home_cards = 0
    away_cards = 0
    points: list[ArtifactChartDatum] = []

    for event in canonical_match.events:
        if event.event_type not in CARD_EVENT_TYPES:
            continue

        if event.team_side == TeamSide.HOME:
            home_cards += 1
        elif event.team_side == TeamSide.AWAY:
            away_cards += 1

        card_label = f"{home_cards}-{away_cards}"
        points.append(
            ArtifactChartDatum(
                x=_minute_label(event),
                y=home_cards,
                team_side=TeamSide.HOME,
                label=card_label,
            )
        )
        points.append(
            ArtifactChartDatum(
                x=_minute_label(event),
                y=away_cards,
                team_side=TeamSide.AWAY,
                label=card_label,
            )
        )

    return points


def save_match_artifact(artifact: MatchArtifact) -> str:
    artifact_path = _artifact_path(artifact.match_id)
    artifact_path.write_text(artifact.model_dump_json(indent=2), encoding="utf-8")
    return str(artifact_path)


def load_saved_match_artifact(match_id: str) -> MatchArtifact:
    artifact_path = _artifact_path(match_id)
    if not artifact_path.exists():
        raise FileNotFoundError(f"artifact '{match_id}' has not been built yet")

    return MatchArtifact.model_validate_json(artifact_path.read_text(encoding="utf-8"))


def build_and_save_match_artifact(session: Session, match_id: str) -> MatchArtifact:
    canonical_match = load_canonical_match(session, match_id)
    artifact = MatchArtifact(
        match_id=canonical_match.metadata.match_id,
        competition=canonical_match.metadata.competition.competition,
        season=canonical_match.metadata.competition.season,
        date=canonical_match.metadata.kickoff_time.date(),
        status=canonical_match.metadata.status,
        home_team=canonical_match.home_team.name,
        away_team=canonical_match.away_team.name,
        score=canonical_match.score,
        lineups=canonical_match.lineups,
        stats=_build_stats(canonical_match),
        timeline=canonical_match.events,
        derived=MatchDerivedData(
            momentum_summary=_build_momentum_summary(canonical_match),
            key_turning_points=_build_key_turning_points(canonical_match),
            top_performers=_build_top_performers(canonical_match),
            notable_facts=_build_notable_facts(canonical_match),
            metrics=_build_metrics(canonical_match),
        ),
        chart_data={
            "stat_comparison": _numeric_stat_points(canonical_match),
            "score_progression": _score_progression(canonical_match),
            "discipline_timeline": _discipline_timeline(canonical_match),
        },
    )

    save_match_artifact(artifact)

    match_record = session.get(Match, match_id)
    if match_record is not None:
        match_record.article_status = ArticleStatus.ARTIFACT_READY
        match_record.updated_at = datetime.now(UTC)
        session.add(match_record)
        session.commit()

    return artifact
