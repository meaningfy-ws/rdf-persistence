# PLAN design: consumer-upgrade-fixes

EPIC: [proposal.md](proposal.md). One stage, one PR, appetite SMALL.

## Decisions

- **D-1 (#871) One carrier per annotation.** One helper in
  `rdf_persistence_generation/model_behaviour.py` returns the schema that carries a given
  annotation: the root when it does, else the single own schema (`own_schemas`) that does, else
  none; more than one carrier is the `behaviour` problem naming all of them. `policy_of`,
  `workflows_of` and every check use it, so what is checked is what is read.
- **D-2 (#872) Required with a default.** `IriPolicy`'s `principal_template` gets `required: true`
  next to its existing `ifabsent`, so settings that omit it are unchanged and the generated type is
  `str`. The protocol stays as it is. `PrincipalIris` joins the top-level exports.
- **D-3 (#869) A leftover file fails.** The read path of hand-written roles and workflow files is
  removed with its warning and its manifest inputs. A `*.roles.yaml` or workflow file beside the
  root schema that the target's manifest does not record as an output fails the hard rule
  `behaviour`, naming the file and the annotation, whether or not the annotation is present
  (DEC-2).
- **D-4 (#869) Shim removed.** `schema_structure.__getattr__` and its `_MOVED_WITH_SHIM` go; the old
  deep import raises `AttributeError` like any other missing name.

## Checks

Narrow checks per edit; `make generate` in the builder's own worktree (manifest inputs);
`make lint check-quality` per task; the lead runs `make check-all`, `make check-spec` and
`make check-docs` once before the PR, after rebasing on develop (P-0050).
