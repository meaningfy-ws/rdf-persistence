# PLAN design: consumer-upgrade-fixes

EPIC: [proposal.md](proposal.md). One stage, one PR, appetite SMALL.

## Decisions

- **D-1 (#871) One carrier per annotation.** One helper in
  `rdf_persistence_generation/model_behaviour.py` returns the schema that carries a given
  annotation: the root when it does, else the single own schema (`own_schemas`) that does, else
  none; more than one carrier is the `behaviour` problem naming all of them. `policy_of`,
  `workflows_of` and every check use it, so what is checked is what is read.
- **D-2 (#872) Align the protocol.** `PrincipalPolicy.principal_template` returns `str | None`, as
  the generated `IriPolicy` field does; the effective policy fills an unset template, so the
  verifier never sees `None`. `PrincipalIris` joins the top-level exports. Rejected first try:
  `required: true` on the schema slot, which `make check-all` showed refuses an explicit `None`, a
  form the library defines as the default for every template (`effective_policy`), and changes the
  reviewed shape snapshot.
- **D-3 (#869) A hand-written file is not read.** The read path of hand-written roles and workflow
  files is removed with its warning and its manifest inputs. With the annotation of the same kind
  present, a file beside the root schema that the manifest does not record as an output still
  fails the hard rule `behaviour` (the 0.34.0 conflict rule, unchanged); without it, the generator
  ignores the file, which the service may read.
  Rejected first form (DEC-2 as first written): any such file fails, with or without the
  annotation. `make check-all` showed it breaks the pinned rule that the generator ignores files
  the service reads (`test_check_reads_no_converter_side_files.py`), and it would refuse a
  deployment's own policy file kept beside the schema (`howto/access.adoc`).
- **D-4 (#869) Shim removed.** `schema_structure.__getattr__` and its `_MOVED_WITH_SHIM` go; the old
  deep import raises `AttributeError` like any other missing name.

## Checks

Narrow checks per edit; `make generate` in the builder's own worktree (manifest inputs);
`make lint check-quality` per task; the lead runs `make check-all`, `make check-spec` and
`make check-docs` once before the PR, after rebasing on develop (P-0050).
