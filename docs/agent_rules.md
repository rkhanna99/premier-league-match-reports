# Agent Development Rules

This repository supports AI-assisted development.

All AI agents (coding assistants, LLM pipelines, automation scripts, etc.)
must follow the rules defined in this document.

The purpose of these rules is to ensure the system remains:

- maintainable
- deterministic
- modular
- understandable by human engineers

These rules apply to both automated agents and human contributors.

---

# Core Philosophy

This project separates **deterministic data processing** from **generative AI output**.

data pipelines produce facts  
LLMs produce narrative

Facts must always come first.

LLMs should never be treated as a source of truth.

The system architecture intentionally ensures that the LLM layer operates only on verified structured data.

---

# Architectural Layers

Agents must preserve the following architectural separation:

ingestion  
normalization  
analytics  
generation  
publishing  
API layer

Each layer has a specific responsibility and must remain independently testable.

Agents must **not merge responsibilities across layers**.

---

# Backend Development Rules

## Keep Route Handlers Thin

FastAPI route handlers should contain minimal logic.

Route handlers should:

- validate input
- call a service function
- return a response

Business logic must live in service modules.

Example flow:

routes → services → data layer

Example structure:

api/routes/matches.py  
services/analytics/build_match_artifact.py

---

## Use Typed Models

All domain objects must be strongly typed.

Preferred tools:

- Pydantic
- SQLModel
- dataclasses

Avoid using raw dictionaries for core domain data.

Structured types make the system easier to validate and debug.

---

## Preserve the Match Artifact Boundary

The **match intelligence artifact** is the central data contract in the system.

Rules:

- The frontend must never depend on raw scraped data
- The LLM must never consume raw provider payloads
- All narrative generation must originate from the artifact

This artifact represents the **validated representation of a match**.

---

## Isolate Provider Logic

External data providers must be isolated.

Scraping and API integrations belong in:

services/ingestion/

Normalization logic must convert provider data into canonical internal models.

Provider-specific schemas should not leak into other layers.

---

# Deterministic First Principle

Before introducing AI generation, agents should ask:

Can this be computed deterministically?

Examples of deterministic data:

- scorelines
- match statistics
- player lineups
- event timelines

Examples of generative output:

- narrative summaries
- editorial tone
- headlines

Deterministic computation should always be preferred when possible.

---

# LLM Integration Rules

## Grounded Generation

The LLM must only receive structured artifact data.

structured artifact → prompt → generation

Raw HTML, raw commentary logs, or scraped pages should not be sent directly to the model.

---

## Prompt Size Discipline

Prompts should remain compact.

Avoid passing:

- full commentary logs
- full scraped page content
- unnecessary raw data

Instead pass summarized structured data.

---

## Schema Outputs

All LLM responses must follow predefined JSON schemas.

Example:

headline  
dek  
summary  
sections

If a response does not match the schema:

retry generation.

---

# Code Quality Rules

Agents must prioritize:

- clear module boundaries
- descriptive function names
- readable code
- predictable behavior

Avoid:

- unnecessary abstraction
- clever but opaque logic
- hidden side effects
- tight coupling between modules

The codebase should remain understandable to engineers unfamiliar with the project.

---

# Repository Structure

Agents should preserve the following layout when possible.

backend/
  app/
    api/
    services/
    schemas/
    models/

frontend/
  components/
  pages/
  styles/

docs/
  architecture.md
  llm_prompt_contract.md
  agent_rules.md

Avoid introducing unnecessary directory depth.

---

# Frontend Design Rules

All frontend work must follow the **Newsprint design system**.

Key principles:

- sharp 90° corners
- visible grid borders
- strong typographic hierarchy
- serif headlines
- high information density

Agents must not introduce:

- rounded corners
- glassmorphism
- gradient UI elements
- soft drop shadows

The design should resemble a **modern digital newspaper layout**.

---

# Performance Rules

Prefer simple architectures.

Agents should prioritize:

- synchronous pipelines first
- local-first development
- container-friendly systems

Avoid introducing heavy infrastructure unless absolutely necessary.

---

# Logging

Major pipeline stages should emit structured logs.

Important stages:

- match ingestion
- artifact creation
- LLM generation
- article publishing

Logs should include:

match_id  
timestamp  
pipeline_stage  
status

This helps debugging and replaying failures.

---

# Testing Guidelines

Critical deterministic layers should be testable.

Testing should focus on:

- artifact generation
- normalization logic
- schema validation

LLM output itself should not be the primary target of automated tests.

---

# AI Agent Behavior

AI agents working on this repository should:

1. Read this document before modifying architecture
2. Extend existing modules instead of creating new ones when possible
3. Ask for clarification before modifying core data contracts
4. Avoid speculative or unnecessary features

Agents should optimize for **clarity and reliability**, not cleverness.

---

# Project Goal

This project exists to demonstrate:

- backend service architecture
- reliable data pipelines
- grounded AI integration
- editorial-quality frontend design

All code changes should reinforce one or more of these goals.