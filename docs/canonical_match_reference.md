# Canonical Match Reference

This document explains what each part of the canonical match schema represents, why it exists, and how it relates to the rest of the system.

The canonical match is defined in `backend/app/schemas/canonical_match.py`.

## Purpose

The canonical match is the normalized, provider-agnostic representation of a finished football match.

It exists to solve three problems:

1. Separate raw provider payloads from internal application logic.
2. Give analytics and generation a stable contract that does not depend on any one data source.
3. Make validation, persistence, and testing deterministic.

The canonical match is the boundary between:

- raw ingestion
- normalized internal data

The match artifact comes after the canonical match and is a derived representation used by analytics and generation.

## Top-Level Structure

The top-level `CanonicalMatch` object contains:

- `metadata`
- `home_team`
- `away_team`
- `score`
- `lineups`
- `stats`
- `events`
- `notes`

These map to the following responsibilities.

### `metadata`

`metadata` answers: what match is this, when did it happen, and what is its lifecycle state.

It contains:

- `match_id`: the canonical internal identifier for the match
- `provider`: the original provider reference if one exists
- `status`: scheduled, in progress, finished, etc.
- `kickoff_time`: the official kickoff timestamp
- `competition`: competition and season context
- `venue`: optional venue details
- `referee`: optional referee name
- `attendance`: optional attendance figure

Why it matters:

- Used as the main match identity in persistence.
- Used to reject invalid ingest cases such as non-finished matches.
- Used later by frontend and publishing for article metadata.

Persistence mapping:

- `metadata.match_id` -> `matches.id`
- `metadata.provider.match_id` -> `matches.provider_match_id`
- `metadata.status` -> `matches.status`
- `metadata.kickoff_time` -> `matches.kickoff_time`
- `metadata.competition.*` -> `matches.competition`, `matches.season`

### `home_team` and `away_team`

These identify the two teams in the match.

Each `TeamIdentity` contains:

- `name`
- `short_name`
- `slug`

Why it matters:

- Used for display in the API and frontend.
- Used to validate that the two teams are not the same.
- Used later by generation so the article always has correct team names.

Persistence mapping:

- `home_team.name` -> `matches.home_team`
- `away_team.name` -> `matches.away_team`

### `score`

`score` is the final result in home/away form.

It contains:

- `home`
- `away`

Why it matters:

- It is one of the core deterministic facts of the match.
- It is required by downstream article generation and validation.

Persistence mapping:

- `score.home` -> `matches.home_score`
- `score.away` -> `matches.away_score`

### `lineups`

`lineups` stores the squad structure associated with each side.

It contains:

- `home`: `TeamLineup`
- `away`: `TeamLineup`

Each `TeamLineup` contains:

- `manager_name`
- `starters`
- `bench`

Each `LineupPlayer` may include:

- `player_id`
- `player_name`
- `position`
- `shirt_number`
- `is_starting`
- `is_captain`
- `minutes_played`

Why it matters:

- Separates starters from bench players explicitly.
- Preserves manager identity as part of the match context.
- Supports lineup rendering in the article page.
- Constrains which players can be referenced later by analytics or generation.
- Preserves matchday squad context in a structured way.

Persistence mapping:

- `home.manager_name` -> `matches.home_manager`
- `away.manager_name` -> `matches.away_manager`
- Each lineup player becomes one row in `lineups`
- Team membership is stored in `lineups.team_side`
- `lineups.is_starting` is derived from whether the player appears under `starters` or `bench`

### `stats`

`stats` is a list of structured match statistics.

Each `MatchStat` contains:

- `stat_key`: canonical stat identifier such as `shots` or `possession`
- `display_name`: optional display label
- `home_value`
- `away_value`
- `unit`

Why it matters:

- Keeps provider-specific stat naming out of the rest of the system.
- Supports deterministic comparisons and chart generation later.
- The model validates that stat keys are unique per match.

Persistence mapping:

- Each stat becomes one row in `match_stats`
- Values are persisted as strings plus a `value_type` so mixed stat shapes are still storable in SQLite

### `events`

`events` is the ordered timeline of key match events.

Each `TimelineEvent` contains:

- `minute`
- `stoppage_minute`
- `sort_order`
- `event_type`
- `team_side`
- `team_name`
- `player_name`
- `secondary_player_name`
- `description`
- `raw_description`

Why it matters:

- It is the deterministic event timeline for the match.
- It supports later construction of key moments, turning points, and match narrative.
- The schema sorts events by minute, stoppage time, and explicit sort order.

Persistence mapping:

- Each event becomes one row in `match_events`

### `notes`

`notes` is a free-form list for any normalized observations that do not yet justify a dedicated field.

Why it matters:

- Useful during early ingestion development when some provider-specific facts still need a home.
- Helps preserve context without weakening the typed core schema.

Current persistence status:

- `notes` are not yet broken out into a dedicated table
- they remain part of the canonical payload and raw payload file

## Supporting Enums

The schema also defines shared enums.

### `MatchStatus`

Represents match lifecycle state:

- `scheduled`
- `in_progress`
- `finished`
- `postponed`
- `cancelled`

Current Phase 1 rule:

- manual ingest only accepts `finished`

### `TeamSide`

Represents team-relative orientation:

- `home`
- `away`

Why it matters:

- Keeps all downstream logic side-aware without repeating team names everywhere

### `MatchEventType`

Represents normalized event categories such as:

- `goal`
- `yellow_card`
- `red_card`
- `substitution`
- `full_time`

Why it matters:

- Gives analytics a stable event taxonomy
- prevents raw provider event labels from leaking deeper into the system

## Validation Rules Already Enforced

The canonical schema currently enforces:

- home and away teams must be different
- stat keys must be unique within a match
- finished matches must include at least 11 starters for both home and away sides
- events are sorted deterministically
- integer bounds for minute, shirt number, attendance, and similar fields

## How the Canonical Match Relates to the Match Artifact

The canonical match is not the same thing as the match artifact.

Canonical match:

- normalized input record
- close to the factual source data
- good for persistence and deterministic processing

Match artifact:

- downstream derived object
- optimized for analytics, chart inputs, and generation
- contains interpreted facts such as turning points or top performers

Current status:

- the canonical match is implemented and can be manually ingested
- the match artifact schema is defined but its builder belongs to the next phase
