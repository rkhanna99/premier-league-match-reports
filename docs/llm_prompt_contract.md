# LLM Prompt Contract
## Premier League Match Report Generation

## Purpose

This document defines the contract between the **match intelligence artifact** and the **LLM generation layer** responsible for producing written match reports.

The goal is to ensure that all AI agents interacting with the system:

- generate consistent editorial content
- rely only on verified match data
- minimize hallucinations
- produce structured outputs compatible with frontend rendering

The LLM must treat the **match intelligence artifact as the single source of truth**.

---

# Generation Pipeline

The LLM never receives raw scraped data.

raw ingestion
↓
data normalization
↓
match intelligence artifact
↓
LLM generation
↓
structured article output
↓
frontend rendering


The artifact acts as a **verified intermediate representation**.

---

# Input Contract

The LLM receives:

1. Match artifact JSON
2. Prompt template
3. Editorial rules

Example artifact:

```json
{
  "competition": "Premier League",
  "date": "2026-03-01",
  "home_team": "Arsenal",
  "away_team": "Chelsea",
  "score": {
    "home": 2,
    "away": 1
  },
  "lineups": {
    "home": ["..."],
    "away": ["..."]
  },
  "stats": {
    "possession": { "home": 58, "away": 42 },
    "shots": { "home": 15, "away": 9 }
  },
  "timeline": [
    { "minute": 14, "event": "goal", "team": "Arsenal", "player": "Bukayo Saka" }
  ],
  "derived": {
    "top_performers": ["Bukayo Saka"],
    "key_turning_points": ["Opening goal shifted momentum"]
  }
}
```

# Output Contract

Example output:

```json
{
  "headline": "",
  "dek": "",
  "summary": "",
  "sections": [
    {
      "title": "",
      "content": ""
    }
  ]
}
```

We would end up with something like this:

```json
{
  "headline": "Arsenal Edge Chelsea 2–1 in London Derby",
  "dek": "Bukayo Saka's early goal helped Arsenal secure a narrow victory at the Emirates.",
  "summary": "Arsenal defeated Chelsea 2–1 in a tightly contested Premier League clash, taking the lead early before resisting late pressure from the visitors.",
  "sections": [
    {
      "title": "Early Breakthrough",
      "content": "Bukayo Saka opened the scoring in the 14th minute..."
    },
    {
      "title": "Chelsea Push Back",
      "content": "Chelsea attempted to respond after halftime..."
    }
  ]
}
```

# Defining the Output

## Headline

A concise match headline.
Requirements:
- Must include both teams
- Must reflect the final score
- No speculation

Example:

```json
Arsenal Edge Chelsea 2–1 in London Derby
```

## DEK

A short subheading expanding on the headline.

Requirements:
- 1-2 Sentences length

Example:
```json
Bukayo Saka's early goal helped Arsenal secure a narrow victory at the Emirates.
```

## Summary

Opening paragraph summarizing:
- result
- major storyline
- key moment

Example:
```json
Arsenal defeated Chelsea 2–1 in a tightly contested Premier League clash,
taking the lead early before holding off late pressure.
```

## Sections

Narrative blocks expanding on the match story.
Recommended sections:
- Early momentum
- Turning points
- Key performances
- Late match developments

```json
{
  "title": "Early Breakthrough",
  "content": "Bukayo Saka opened the scoring in the 14th minute..."
}
```

# Prompt Template

You are a football journalist writing a match recap for a Premier League game.

Use ONLY the information contained in the match artifact below.

Do NOT invent events, players, or statistics.

Write in a professional sports journalism tone similar to The Athletic or BBC Sport.

Return output strictly in the JSON schema defined below.

MATCH ARTIFACT:
{artifact_json}

Editorial Style Guidelines

The writing style should be:
- factual
- neutral
- descriptive
- concise
Avoid:
- speculation
- dramatic exaggeration
- unsupported claims

Good tone example:

```json
Arsenal controlled much of the midfield during the second half, limiting Chelsea to a handful of clear chances.
```

Bad tone example:

```json
Arsenal completely dominated Chelsea in one of the greatest performances ever.
```

Hallucination Prevention Tools:

The LLM must follow these constraints:
1. Never introduce players not present in the artifact
2. Never invent statistics
3. Never infer tactics not supported by events
4. Never create new timeline events
If data is missing:
- omit the detail
- do not fabricate information

# Validation Rules

After generation, the system should perform validation checks:
- headline contains both team names
- scoreline matches artifact
- mentioned players exist in artifact
- JSON schema is valid
If validation fails:
- retry generation
- log the failure

# Definition of Success
The LLM system is considered successful when:

- it consistently generates accurate grounded match recaps
- it produces structured outputs compatible with frontend rendering
- it requires minimal manual editing