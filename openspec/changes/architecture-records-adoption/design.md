> Derives from: [`proposal.md`](proposal.md) (EPIC `architecture-records-adoption`), DEC-1 to DEC-6.

# Design: architecture records and the shared checks

Sources, both at skillery `v5.1.0`: the upgrade guide `docs/development/upgrading-to-5.md` and, for
the records move, `docs/bundles/meaningfy-building/architecture-records.md`. "The template" is
`skills/project-setup/assets/templates/` of the `meaningfy-building` plugin 5.1.0. Links:
[upgrade from 4.x](https://github.com/meaningfy-ws/skillery/blob/v5.1.0/docs/development/upgrading-to-5.md#from-4x),
[Am I done?](https://github.com/meaningfy-ws/skillery/blob/v5.1.0/docs/development/upgrading-to-5.md#am-i-done),
[move an existing project](https://github.com/meaningfy-ws/skillery/blob/v5.1.0/docs/bundles/meaningfy-building/architecture-records.md#move-an-existing-project).

## Order of work

1. Teach `check_docs.py` the second module, then move the pages, then fill the records as `draft`.
2. Clear the strict typing and Semgrep findings in files nobody else is editing.
3. Switch the checks on in one place: the `Makefile`, the configs, CI and the instructions.
4. The owner reads the architecture page; the rows become `present`.

Steps 1 and 2 add no gate, so they can land while `assurance-retrofit` is in delivery.

## Before the checks are wired (stages 1 and 2)

The shared rules and the record schema come from the release, fetched once per worktree:

```
mkdir -p temp/skillery && curl -fsSL https://github.com/meaningfy-ws/skillery/archive/v5.1.0.tar.gz \
  | tar -xz -C temp/skillery --strip-components=1
```

Below, `SK` is `temp/skillery`, and

- **records check** = `uv run python scripts/quality/check_records.py architecture SK/quality/architecture-records/records.yaml openspec/changes && uv run python scripts/quality/check_page.py architecture openspec/architecture-read-back.txt`
- **semgrep count** `<paths>` = `uvx --from semgrep==1.185.0 semgrep --config SK/quality/semgrep/rules --error <paths>`
- **reason count** `<paths>` = `uvx --from semgrep==1.185.0 semgrep --config SK/quality/semgrep/suppressions --disable-nosem --error <paths>`

## Decisions

### D-1 Moved pages keep their old address
The overview and the 19 ADR pages with their index move to
`architecture/modules/architecture/pages/` (`index.adoc`, `decisions/`), with their text and
`include::` blocks. Each moved page declares `:page-aliases: ROOT:<old path>`, so published links and
the `ROOT` pages that link there keep working. So no page outside the move is edited for its links,
except `nav.adoc`. The other pages of `ROOT`'s `architecture/` folder do not move (DEC-2).

### D-2 The docs checks learn the module before anything moves
`docs/tools/check_docs.py` and `docs/tools/llms_index.py` (`llms.txt`) read both modules. Because:
today a link written `architecture:...` is skipped and a page outside `ROOT` is unread, so the move
would turn checks off.

### D-3 Records start as `draft`
Stages 1 to 3 write `draft` rows only, so no delivery stops for a reading. Stage 4 asks the owner to
run `make page-read` once, then flips the rows.

### D-4 Semgrep gates the packages, reports on the tests (DEC-6)
`check-semgrep` runs the gating and suppression rules with `--error` on `rdf_persistence`,
`rdf_persistence_generation` and `test-control`, and without `--error` on `tests`. A package finding
is silenced per line, `# nosemgrep: <rule> -- <reason>`, after reading the line: a SPARQL line must
interpolate only constants and escaped terms. A line that does not is a defect: fix it with a test
first. No exception class and no module moves (public imports stay).

### D-5 The repository keeps its own architecture check
`make check-architecture` stays `lint-imports`. `check_contracts.py` is copied, because
`check-setup` asks for the file, and no target calls it. `check-port-contracts` stays out of
`CHECKS`: its override `off` in `quality-profile.toml` stands. `check-all` keeps running one job at
a time (`JOBS ?= 1`, the machine is shared) and runs no test lane twice. checkmake reads a
target-specific variable line as a second target, so those lines move to `test-targets.mk`.

### D-6 Sweeps are one task over many files
A task marked *sweep* makes one mechanical edit per flagged line (a type argument, a comment),
changes no behaviour, and is done when the tool's count over its paths is zero. It may change more
than `task_max_files` files, and carries no `impact` line: no signature or behaviour changes at run
time. A sweep that needs a behaviour change stops and becomes its own task, with `impact`.

### D-7 Pins
`QUALITY_VERSION = v5.1.0`, not the guide's `v5.0.0`; `OPENSPEC_VERSION = 2.4.1`, not `1.4.1`.

### D-8 Gate files are named in a commit line
The pull request of stage 3, and of stage 4, holds a commit whose message names, on a line with
`D-8`, every gate file, config and suppression set it changed, and every changed path under
`architecture/` by its full path, so `check-integrity` accepts it.

### D-9 Spec delta written inline
One requirement set, added to `rp-developer-checks` (no existing requirement is restated, so
`assurance-retrofit`'s delta to the same capability archives beside it).

### D-10 Our ADR numbers stay
`adr-001` to `adr-019` become records `ADR-0001` to `ADR-0019`, so every "ADR-n" already written
keeps its meaning. `check-setup` also asks for the file
`decisions/adr-0001-record-architecture-decisions.adoc`: it is added as the page that describes the
practice, titled without a number, with no record row.

### D-11 LinkML joins the `dev` group
The record checks need LinkML, and the job `artefacts` installs only the `lint` and `dev` groups.
`dev` takes the pin of the `generate` extra; the wheel's dependencies do not change.
`check-architecture` reads test control from its source folder (`PYTHONPATH`), since the job
installs no workspace member.

### D-12 What the draft rows hold
Every record row: `status` `draft`; `realised_by`, `read_by`, `read_on` empty;
`confirmation_strength` `reviewed` and `confirmation` "Read by the owner on the architecture page",
but components: `checked`, `make check-architecture`.

Decision `level` by ADR number: `L1` 016, 017, 019; `L2` 003, 005, 006, 010, 015, 018; `L3` 001,
002, 004, 007, 008, 009, 012, 014; `L4` 011, 013.

Standing risks, `kind` `risk`, `priority` in this order, `measure` the answer the risk's table gives:
`RK-1` reading records becomes a rubber stamp or blocks delivery (RISK-2); `RK-2` a newer skillery
changes the checks (RISK-3); `RK-3` the checks need the network (RISK-7); `RK-4` `check-setup` reads
an unpinned manifest (RISK-8). `concerns` and `mitigated_by` stay empty. RISK-1 and RISK-4 to
RISK-6 end with this change and get no row.

`artefacts.csv` is not a record table: each row copies the template's row for an artefact whose
`path` exists here, with that path.

### D-13 Stages 3 and 4 are held by the hand-over
`roadmap.yaml` lists no `starts_after`, or stages 1 and 2 could not start (DEC-4). The queue offers a
started EPIC's next task whatever `starts_after` says, so restoring it later would hold nothing.
`tasks.md`, stage 3, states the two steps that hold it instead.

### D-14 Assumed: who owns each need, and who reads (DEC-7)
Assumed by the planner; no file of the repository says it. The owner confirms or corrects both in
stage 4 (task 4.1).

The stakeholders are the actors of `requirements/use-cases.adoc`: `SH-1` Application developer,
`SH-2` API client, `SH-3` System architect, `SH-4` Toolkit developer.

| Need | `owned_by` |
|---|---|
| N-1 store aggregates as RDF | `SH-1` |
| N-2 refuse a change on stale data | `SH-2` |
| N-3 one database per tenant | `SH-3` |
| N-4 metadata and registry graphs | `SH-1` |
| N-5 load, replace and drop an RDF file | `SH-1` |
| N-6 keep uploaded files | `SH-2` |
| N-7 authenticate and administer accounts | `SH-3` |
| N-8 allow or refuse by role, rules as data | `SH-3` |
| N-9 HTTP API with a published contract | `SH-2` |
| N-10 test without servers and against the real store | `SH-1` |
| N-11 catalogue of tenants and grants | `SH-3` |

`architecture/readers.txt` holds one line: `Eugeniu Costetchi`, the git user name of the owner.

## With `assurance-retrofit`

**Needed from it:** `quality-profile.toml` with tier `critical` (on `develop`), its `contracts`
override removed, and its `Makefile` changes, all present once it is archived.

**Its files, not touched by stages 1 and 2:** its change folder; `Makefile`; `setup.cfg`;
`tests/conftest.py`; `rdf_persistence/testkit/{store_conformance,fake_store,file_store_conformance}.py`;
`rdf_persistence/tenancy/services/tenant_restore.py`;
`docs/modules/ROOT/pages/develop/index.adoc`; `tests/audit/equivalent-mutants.md`;
`quality-profile.toml`; its new test files. Stage 3 takes the four library files after it is
archived. `tests/audit/scenario-map.csv` and `roadmap.html` are generated: on a conflict,
regenerate.

**Never touched:** its contracts, its tests and its mutation settings.

## Invariants

None: the change moves pages, adds record rows, type arguments and comments, and wires checks. No
write path of stored data changes.

## Error matrix

| Case | Detection | Behaviour | Fallback |
|---|---|---|---|
| A moved page's old URL or xref | `make build-docs` | the alias serves it | rewrite that xref to `architecture:` |
| A broken link, missing quadrant or consumer term under `architecture/` | `make check-docs` (D-2) | fails naming page and finding | fix the page |
| A record names as present a missing file | `make check-records` | fails naming the row | fix the path, or set the row back to `draft` |
| A present record edited, no reading | `make check-records` | fails | the owner runs `make page-read` |
| The release download fails | `quality-fetch` | stops with its message; no check passes without its rules | rerun; offline, use the fetched `.quality/` |
| A `nosemgrep` or `noqa` with no reason | the suppression rule | fails naming the line | write the reason |
| A type argument changes what a consumer's type checker accepts | the consumer's type check | a new type error there | the `CHANGELOG.md` entry names the type (RISK-4) |
| A comment changes a generator input's hash | pytest session start | stops until `make generate` | the task's builder runs it in its own worktree |
| A dependency of a check missing in CI | the job `artefacts` | the job fails | add it to `lint` or `dev` (D-11) |
| An `architecture/`-only pull request | `ci.yaml` filters | CI runs in full, `artefacts` included | none needed |

## Anti-patterns

| Don't | Why | Instead |
|---|---|---|
| Add `--exclude-rule` or a path exclusion, or edit a shared rule, to reach zero | the finding disappears unread, and `check-setup` reports the edit | silence one line with a reason (D-4) |
| Write a record row for every architecture paragraph | rows no check reads go stale | only what a check reads |
| Mark a row `present` before the reading | the record claims a confirmation nobody gave | `draft` until stage 4 (D-3) |
| Run the scaffold over the repository | it writes `infra/`, sample tests and tutorial pages | copy the named files only |
| Leave a table empty where the fact exists | the check passes on nothing | fill it, or name it absent in the pull request |

## Risks

RISK-1 to RISK-3 are in the proposal; D-1 answers RISK-1 with aliases.

| Id | Risk | Answer |
|---|---|---|
| RISK-4 | Type arguments on public generics surface new errors in the consumer's type check | accept: the change is type-level; name the changed public names in the changelog |
| RISK-5 | Antora does not resolve an xref through a cross-module alias | stage 1 proves it with `make build-docs`; fallback: rewrite the xrefs, `develop/index.adoc` last |
| RISK-6 | New code from `assurance-retrofit` adds findings after stage 2 | stage 3 reruns every count before wiring |
| RISK-7 | The release's quality checks need the network in CI and at first local run | accept: pinned tag, hashes of the two binaries in `tools.sha256` |
| RISK-8 | `check-setup` reads its manifest from the unpinned `releases` branch, so its report can change with no change here | accept: it is on demand, not a gate |
| RISK-9 | The hold of D-13 is a line a person writes and later clears: a forgotten clear leaves stages 3 and 4 idle | accept: the line names what it waits for, and the queue reports the EPIC as held |

## Tests moved or rewritten

None moved. `tests/unit/tooling/test_check_docs.py` and `test_docs_llms.py` gain cases, and
`test_shared_checks.py` is new: all in the unit lane (`make test-unit`, nightly). Assertions of
`test_lanes.py` follow the lines that move to `test-targets.mk` and gain the job `artefacts`; same
lane, same proof.

The behaviour is developer tooling, proven by the `make` commands each task names and by tooling
tests carrying `spec` markers. The two checks that need the owner's reading are `@manual`
scenarios in `features/records.feature`, run in task 4.1.
