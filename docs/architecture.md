# Architecture Notes

The repository is organized around a deterministic match intelligence boundary:

1. Ingestion captures provider payloads and stores raw responses for replay.
2. Normalization converts provider data into the canonical match schema.
3. Analytics builds a validated match artifact for charts and editorial facts.
4. Generation consumes only the artifact and emits structured article JSON.
5. Publishing merges deterministic data and generated copy for rendering.

## Current Phase 1 State

Phase 1 is now implemented as a working backend foundation, not just a schema draft.

What exists today:

- FastAPI application bootstrap
- canonical match schema and match artifact schema
- SQLModel persistence tables for matches, events, stats, lineups, and generated articles
- local SQLite configuration
- manual finished-match ingest route
- deterministic match artifact builder
- saved artifact JSON output under processed data
- debug artifact endpoint
- raw payload capture for replay/debugging
- automated tests covering schema validation and manual ingest persistence

What does not exist yet:

- provider-specific ingestion clients
- normalization from a real external payload into `CanonicalMatch`
- LLM generation pipeline
- publishing layer
- frontend rendering

## Runtime Flow Today

The currently implemented flow is:

1. A finished `CanonicalMatch` payload is submitted to `POST /api/admin/ingest/manual`
2. The backend validates that the match status is `finished`
3. The canonical payload is written to disk as a raw replayable JSON file
4. The backend upserts the match row into SQLite
5. Existing match events, stats, and lineups for that match are replaced
6. Fresh event, stat, and lineup rows are inserted

This means the current ingest path is deterministic and idempotent at the match level.

Submitting the same `match_id` again updates the existing match and replaces its child rows.

## Current API Surface

Implemented endpoints:

- `GET /api/health`
- `POST /api/admin/ingest/manual`
- `POST /api/admin/artifact/{match_id}`
- `GET /api/debug/artifact/{match_id}`

The manual ingest endpoint accepts the canonical schema directly. It is intended for Phase 1 development and controlled data entry while provider-specific ingestion is not yet built.

## SQLite Storage Model

The backend uses a file-based SQLite database by default.

Default database file:

- `data/processed/premier_league.db`

Important detail:

- this is not an in-memory database in normal app usage
- it is a physical `.db` file on disk
- it is created when the backend starts up or when code explicitly initializes the schema

The engine is configured from backend settings, and the parent directory is created automatically if it does not exist.

Environment variables are namespaced with `PLMR_` to avoid collisions with generic shell variables like `DEBUG`.

Examples:

- `PLMR_DATABASE_URL`
- `PLMR_DEBUG`

## Raw Payload Storage

Manual ingest also writes the submitted canonical JSON to:

- `data/raw/manual/<match_id>.json`

Built match artifacts are written to:

- `data/processed/artifacts/<match_id>.json`

This is intentionally separate from the SQLite tables.

Why:

- SQLite stores the normalized structured records used by the app
- raw payload files preserve the exact submitted object for replay and debugging

## Persistence Mapping

The current persistence shape is:

- `matches`: one row per match
- `match_events`: one row per normalized event
- `match_stats`: one row per normalized stat
- `lineups`: one row per player entry
- `generated_articles`: reserved for later phases

The canonical match document maps into these tables through the manual ingest service.

## How to Verify Manual Ingest Is Working

The Phase 1 tests prove that the ingest code works, but they do not populate your default on-disk database.

Why:

- tests override the database URL and use a temporary SQLite file created by pytest
- that temporary database is isolated from your default local database

So if you have not run the app or called the ingest service yourself, your default `data/processed/premier_league.db` may not exist yet or may still be empty.

To verify manual ingest locally:

1. Start the API
2. POST a finished canonical match to `POST /api/admin/ingest/manual`
3. Confirm that these files now exist:
   - `data/processed/premier_league.db`
   - `data/raw/manual/<match_id>.json`
4. Inspect the SQLite tables

Useful commands:

```bash
ls -l data/processed/premier_league.db
sqlite3 data/processed/premier_league.db ".tables"
sqlite3 data/processed/premier_league.db "select id, home_team, away_team, home_score, away_score from matches;"
sqlite3 data/processed/premier_league.db "select match_id, event_type, minute from match_events order by minute;"
```

## Testing vs Local Runtime

There are two SQLite contexts in the project right now.

Test context:

- temporary SQLite file created under pytest's temp directory
- used so tests are isolated and disposable

Local runtime context:

- `data/processed/premier_league.db`
- persists between runs until you delete it

This distinction is the main reason it can feel like "the tests passed but I do not see a database yet."

## Next Architectural Step

The next step is Phase 2:

1. ingest a real provider payload
2. normalize it into `CanonicalMatch`
3. enrich the deterministic `MatchArtifact` with more robust derived logic and chart datasets
4. expose public match and artifact read paths
