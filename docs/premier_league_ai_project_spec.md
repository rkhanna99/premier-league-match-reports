# Automated Premier League Match Report Generator

## Purpose
This document is the working spec for AI agents and human contributors building an automated Premier League post-match reporting platform. The system ingests match data after a fixture finishes, transforms structured events and commentary into a trustworthy narrative summary, generates visualizations, and publishes a newsprint-style article.

The goal is to build a portfolio project that demonstrates strong backend engineering, practical AI integration, data pipelines, and frontend design execution without requiring meaningful ongoing infrastructure cost.

## High-Level Product Vision
After each Premier League match ends, the platform should automatically:

1. Fetch match data, lineups, statistics, and commentary.
2. Normalize and persist the data in a structured schema.
3. Build deterministic derived metrics and chart-ready datasets.
4. Generate an LLM-based written match recap grounded in retrieved match facts.
5. Render a polished article page with lineups, charts, key moments, and metadata.
6. Publish the content as a blog post/newsletter entry.

This is not a live match product. Near-real-time updates are out of scope for the MVP. The system runs after final whistle or on a scheduled delay.

---

## Key Architectural Tweak
### Separate the pipeline into a **deterministic match intelligence layer** and a **generative presentation layer**.

This is the most important architectural decision in the project.

Instead of sending raw commentary directly into an LLM and asking it to "write the article," the system should first build a structured, validated match artifact that becomes the source of truth.

### Why this matters
- Reduces hallucination risk.
- Makes the system cheaper to run because prompts are smaller and more focused.
- Makes debugging easier because the data transformation and the generation steps are decoupled.
- Lets the frontend render a useful article even if the LLM step fails.
- Makes the project look much more senior from a systems design perspective.

### Recommended flow
1. **Raw ingestion**
   - scrape/fetch commentary, lineups, events, and stats
2. **Normalization**
   - convert data into a canonical internal schema
3. **Match intelligence artifact**
   - build a JSON object containing verified facts, derived metrics, timeline summaries, player/team stats, and chart inputs
4. **LLM generation**
   - feed the structured artifact into the LLM to generate title, dek, summary, and section copy
5. **Rendering/publishing**
   - combine deterministic data visualizations + generated copy into the frontend article template

### Match intelligence artifact example
```json
{
  "match_id": "epl-2026-ars-che-001",
  "competition": "Premier League",
  "date": "2026-03-01",
  "status": "finished",
  "home_team": "Arsenal",
  "away_team": "Chelsea",
  "score": {"home": 2, "away": 1},
  "lineups": {
    "home": [{"name": "...", "position": "..."}],
    "away": [{"name": "...", "position": "..."}]
  },
  "stats": {
    "possession": {"home": 58, "away": 42},
    "shots": {"home": 15, "away": 9},
    "shots_on_target": {"home": 6, "away": 3},
    "corners": {"home": 8, "away": 2}
  },
  "timeline": [
    {"minute": 14, "type": "goal", "team": "Arsenal", "player": "..."},
    {"minute": 67, "type": "yellow_card", "team": "Chelsea", "player": "..."}
  ],
  "derived": {
    "momentum_summary": "Arsenal controlled the middle third after halftime.",
    "key_turning_points": ["...", "..."],
    "top_performers": ["...", "..."]
  },
  "chart_data": {
    "shots_by_minute": [...],
    "xg_progression": [...],
    "possession_blocks": [...]
  }
}
```

The LLM should summarize this artifact, not invent facts from an unstructured scrape.

---

## MVP Scope
### Backend
- Python + FastAPI service
- Scheduled or manual post-match pipeline trigger
- Data ingestion module for match stats/commentary
- Canonical match schema and persistence layer
- LLM summarization service
- Chart generation service
- Article assembly and publish-ready JSON/Markdown/HTML output

### Frontend
- Newsprint-style editorial match report pages
- Homepage/index of generated reports
- Match report layout with headline, dek, metadata, lineups, visuals, and article body
- Responsive grid-based UI aligned to the provided design system

### Out of Scope for MVP
- Live updates during the match
- User accounts/authentication
- Commenting/social features
- Multi-league support beyond Premier League
- Paid hosting or expensive managed services

---

## Suggested Tech Stack
### Backend
- FastAPI
- Python 3.11+
- Pydantic
- SQLModel or SQLAlchemy
- SQLite for MVP
- APScheduler or cron-based task execution
- BeautifulSoup / requests for scraping if permitted by source terms
- Pandas for shaping match/stat datasets
- Matplotlib and/or Plotly for charts
- Jinja2 or Markdown templates for article rendering

### AI Layer
- Local-first option: Ollama + Llama 3 or equivalent small model
- Optional hosted model path later
- Prompt templates stored in version-controlled files
- Strict grounding using the match intelligence artifact

### Frontend
- React / Next.js preferred if building a full app
- Tailwind CSS
- class-variance-authority
- tailwind-merge
- lucide-react
- Typography and layout must follow the Newsprint design system provided by the user

---

## Proposed Backend Service Boundaries
Organize the backend into small, explicit modules.

### 1. ingestion
Responsibilities:
- Fetch raw match data from sources
- Retry/transient error handling
- Save raw payloads for debugging

Possible files:
- `services/ingestion/sofascore_client.py`
- `services/ingestion/fetch_match_data.py`

### 2. normalization
Responsibilities:
- Convert provider-specific payloads into canonical internal models
- Validate required fields
- Resolve naming mismatches

Possible files:
- `services/normalize/match_normalizer.py`
- `schemas/canonical_match.py`

### 3. analytics
Responsibilities:
- Compute derived metrics
- Build chart datasets
- Produce key moments summaries using deterministic logic where possible

Possible files:
- `services/analytics/build_match_artifact.py`
- `services/analytics/chart_inputs.py`

### 4. generation
Responsibilities:
- Build prompts from structured artifact
- Call local or hosted LLM
- Return title, subtitle, summary, and article sections

Possible files:
- `services/generation/prompt_builder.py`
- `services/generation/llm_client.py`
- `services/generation/generate_article.py`

### 5. publishing
Responsibilities:
- Merge deterministic data + generated copy
- Render final output into JSON/Markdown/HTML
- Store article and assets

Possible files:
- `services/publish/render_article.py`
- `services/publish/save_article.py`

### 6. api
Responsibilities:
- Expose endpoints for match list, match detail, article detail, and regeneration

Possible files:
- `api/routes/matches.py`
- `api/routes/articles.py`
- `api/routes/admin.py`

---

## Suggested Data Model
At minimum, the database should contain:

### matches
- id
- provider_match_id
- competition
- season
- kickoff_time
- status
- home_team
- away_team
- home_score
- away_score
- raw_payload_path
- article_status

### match_events
- id
- match_id
- minute
- event_type
- team
- player_name
- secondary_player_name
- raw_description

### match_stats
- id
- match_id
- stat_key
- home_value
- away_value

### lineups
- id
- match_id
- team_side
- player_name
- position
- is_starting

### generated_articles
- id
- match_id
- slug
- headline
- dek
- summary
- body_markdown
- artifact_json
- render_json
- published_at
- llm_model

---

## Primary API Endpoints
### Public
- `GET /api/matches`
- `GET /api/matches/{match_id}`
- `GET /api/articles/{slug}`
- `GET /api/articles`

### Internal/Admin
- `POST /api/admin/ingest/{match_id}`
- `POST /api/admin/generate/{match_id}`
- `POST /api/admin/publish/{match_id}`
- `POST /api/admin/regenerate/{match_id}`

### Optional
- `GET /api/health`
- `GET /api/debug/artifact/{match_id}`

The debug artifact endpoint is very useful during development.

---

## Agent Work Rules
All AI coding/design agents working on this repository should follow these rules.

### General Rules
- Do not introduce unnecessary paid infrastructure.
- Prefer local-first, container-friendly tools.
- Make all business logic explicit and testable.
- Keep provider-specific scraping logic isolated from canonical domain models.
- Never let the frontend depend directly on raw provider payloads.
- Treat the match intelligence artifact as the source of truth for generated content.
- Separate deterministic computations from generative logic.
- Preserve developer ergonomics: strong typing, clean module boundaries, descriptive names.

### Backend Rules
- Use Pydantic models for request/response and internal artifact validation.
- Keep route handlers thin; place logic in services.
- Save raw payloads for replay/debugging when practical.
- Add structured logging around pipeline stages.
- Make LLM prompts deterministic and version-controlled.
- Support graceful degradation if the LLM call fails.

### Frontend Rules
- Follow the provided Newsprint design system exactly.
- Favor explicit borders, editorial hierarchy, and sharp-corner geometry.
- Do not add rounded corners, glassmorphism, gradients, or soft shadows.
- Build reusable UI primitives consistent with the user’s design tokens.
- Optimize for readability, hierarchy, and editorial credibility.
- Maintain accessibility and responsive behavior across devices.

---

## Frontend Design Requirements
The frontend must embody the provided Newsprint design system.

### Non-negotiable design constraints
- Permanent light mode
- Off-white paper background
- Black borders and typography
- Zero border radius everywhere
- Serif-heavy editorial typography
- Dense grid-based layouts
- Explicit visible borders between sections/columns
- Sparse use of red accent color
- Flat design with optional hard-offset hover shadow only
- Strong hierarchy between hero headline, metadata, and body

### Important page sections
1. **Header**
   - publication name
   - edition metadata
   - date/volume line
   - navigation
2. **Hero article block**
   - giant serif headline
   - dek/subheading
   - metadata row
   - match scoreline
3. **Lineups section**
   - structured two-column lineup presentation
4. **Charts section**
   - bordered editorial cards for visualizations
5. **Match recap body**
   - multi-section article layout
   - optional drop cap
6. **Key moments / ticker / stat strip**
   - mechanical, high-contrast information treatment
7. **Footer**
   - edition-like metadata and minimal link blocks

### Frontend implementation guidance
- Centralize tokens for colors, typography, spacing, borders, and shadows.
- Prefer reusable layout primitives and card/button variants.
- Preserve accessibility and semantic HTML.
- Use Tailwind utilities and custom CSS helpers for textures and sharp-corner enforcement.

---

## Recommended Repository Structure
```text
project-root/
  backend/
    app/
      api/
      core/
      models/
      schemas/
      services/
        ingestion/
        normalize/
        analytics/
        generation/
        publish/
      templates/
      main.py
    tests/
    pyproject.toml
  frontend/
    src/
      app/
      components/
      lib/
      styles/
    package.json
  data/
    raw/
    processed/
    generated/
  docs/
    architecture.md
    prompts/
```

---

## Implementation Phases
### Phase 1: Foundation
- Set up FastAPI backend
- Define canonical models
- Create local SQLite schema
- Add manual ingest path for a single finished match

### Phase 2: Deterministic artifact pipeline
- Normalize stats, events, and lineups
- Build match intelligence artifact
- Save artifact JSON
- Add chart dataset generation

### Phase 3: LLM generation
- Create prompt templates
- Generate title/dek/body from artifact
- Add fallback if model call fails

### Phase 4: Publishing + frontend
- Build article page using the Newsprint design system
- Render article content, charts, and lineups
- Create home/index page of reports

### Phase 5: Automation
- Add scheduled ingestion/publish workflow
- Add status tracking and regeneration tools
- Improve logs, retries, and test coverage

---

## Quality Bar
This project should feel like a real software system, not a hackathon demo.

It should communicate:
- backend service design
- reliable data pipelines
- practical AI grounding
- strong product thinking
- polished editorial frontend execution

Every implementation choice should support at least one of those signals.

---

## Resume Framing
This project is intended to support resume bullets such as:

- Built an automated data pipeline that ingests Premier League match statistics and commentary, normalizes provider data, and generates structured match artifacts for downstream analysis and publishing.
- Integrated large language models to convert verified match data into grounded post-match reports, reducing hallucination risk through a deterministic intermediate representation.
- Developed a full-stack publishing workflow that combines AI-generated narratives with dynamic statistical visualizations and editorial-style frontend layouts.

---

## Open Questions
These can be answered before implementation begins.
- Which data source is preferred for the MVP?
- Will the frontend be React or Next.js?
- Should charts be rendered server-side as images or client-side as interactive components?
- Should article generation output Markdown, HTML, or both?
- Is local Ollama generation sufficient for MVP quality?
- What minimal caching/replay strategy is needed for scraped data?

---

## Definition of Done for MVP
The MVP is complete when:
- A finished Premier League match can be ingested manually.
- The backend can produce a validated match intelligence artifact.
- The system can generate a grounded written recap from that artifact.
- At least two useful visualizations appear in the article.
- The frontend renders a complete responsive article page in the Newsprint style.
- A reader can open the generated page and understand the match outcome, key events, lineups, and major statistical storylines.


