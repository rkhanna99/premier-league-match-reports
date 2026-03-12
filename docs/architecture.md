# Architecture Notes

The repository is organized around a deterministic match intelligence boundary:

1. Ingestion captures provider payloads and stores raw responses for replay.
2. Normalization converts provider data into the canonical match schema.
3. Analytics builds a validated match artifact for charts and editorial facts.
4. Generation consumes only the artifact and emits structured article JSON.
5. Publishing merges deterministic data and generated copy for rendering.

Phase 1 currently locks down the canonical schema and persistence tables only.

