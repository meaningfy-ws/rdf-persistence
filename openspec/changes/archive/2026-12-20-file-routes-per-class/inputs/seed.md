# Seeds (secondary; never groomed)

Captured 2026-12-08 by the coordinator. The issues' bodies at that date are in `issues/`:
- #980 comes from the first consumer and was checked against v0.40.0.
- #753 is the validator's file read.
- #947 and #948 are `split-the-api-kit` stage 5's deferred memory and hardening items.

Facts checked on `develop` 150b9dc04:
- `max_file_bytes` is read in `api/services/file_upload.py` and `multipart_upload.py`, and in
  `api/entrypoints/file_routes.py` and `kit_files.py`.
- `declined_moves` is the per-class decline pattern to follow (`api/entrypoints/route_assembly.py`).
- `Session.load_graph` exists (`persistence/services/loaded_graphs.py`).

No question round was held (the owner: "continue without questions"). Each decision is a DEC, open
to the owner's overrule at sign-off.
