# Seeds (secondary; never groomed)

Captured 2026-12-08 by the coordinator. The issues' bodies at that date are in `issues/`: #982,
#983, #984, #985 and #986. They come from the first consumer, which calls the typed client from a
server and tests against it, and they were checked against v0.40.0.

Facts checked on `develop` 150b9dc04:
- `typescript-client` is read in `rdf_persistence_generation/config.py` and
  `extensions/typescript.py`.
- The loopback helper is `tests/integration/client/loopback.py`.
- uvicorn is in `pyproject.toml`.

Four sibling bugs of the same template (#987 to #990) are not here. They go to a fix session first
(`README.md`, ninth wave).

No question round was held (the owner: "continue without questions"). Each decision is a DEC, open
to the owner's overrule at sign-off.
