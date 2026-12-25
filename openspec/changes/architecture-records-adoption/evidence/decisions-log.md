# Decisions log

## Shaping and planning

2026-12-24 · proposal · Semgrep figures recounted with the tests scanned; the 2026-12-23 count of 125 left them out, Semgrep skips `tests/` without a `.semgrepignore` · completeness check
2026-12-24 · proposal · "Am I done?" table named as the acceptance source; measured rabbit-holes closed; the `check_docs.py` blind spot added · completeness check
2026-12-24 · DEC-6 · assumed, awaiting the owner · test findings are outside the shaped triage
2026-12-24 · D-9 · spec delta written inline, not by a subagent · the worker was told not to use helpers
2026-12-24 · D-10, D-11 · existing ADR numbers kept; LinkML joins the `dev` group · gate run 1
2026-12-24 · gate · passed at run 2 (9/10, inline); pull request held as a draft · DEC-6 and the start of stages 1 and 2 await the owner
2026-12-24 · DEC-4 · changed by the owner: stages 1 and 2 start before `assurance-retrofit` is archived, 3 and 4 wait; `starts_after` emptied in `roadmap.yaml` · owner: "Then implement ASAP"
2026-12-24 · DEC-6 · lead decision by recommendation, the owner may overturn it: Semgrep gates the packages, reports on the tests · the 1,519 test findings are outside the shaped triage
2026-12-24 · DEC-7 · owner: need owners and reader name marked assumed until stage 4; the gate passes at 8.7/10 or more · "Yes: mark as assumed, merge at 8.7 or more"

## Delivery decisions

- D-15 · stage 1 · the adversarial tester runs on task 1.1: the docs checks are a gate, and a silent no-op in them is the risk D-2 names; the coordinator's task asks for a tester. Undo: drop its tests.
- D-16 · stage 1 · builders use no Serena: the session's Serena project is another worktree. Undo: activate the stage worktree.
- D-17 · stage 1 · no reindex or impact at stage start: `tasks.md` carries each task's impact lines; `detect_changes` runs once before `make check-all`. Undo: run `make reindex-graph` and `impact`.
- D-18 · stage 1 · tasks 1.5 to 1.9 are one commit: they share the nav, `llms.txt` and the overview. Undo: none needed.
- D-19 · stage 1 · the `specs` row of `artefacts.csv` stays as the template has it, though its `derived_from` names `use-case-files`, which has no row here; stage 3 settles it when it wires `check-artefacts`. Undo: drop the row.
- Under the floor · stage 1 · `check_docs.py` does not follow a module-prefixed `include::` (`ROOT:partial$…`), before or after this stage; no page uses the form. Tester, task 1.1.
- D-21 · stage 1 · checker: the stage does touch a security surface, the copied `scripts/quality/` run subprocesses and `external_sources.py` downloads from a URL. No attack tests are written for them: they are byte copies of skillery 5.1.0 and no target runs them until stage 3. Undo: brief a tester on them.
- Follow-up issue for every finding under the floor, all stages: #1235.
- D-20 · stage 1 · accepted Critical from the review: the needs, decision and risk rows moved from pages into `architecture/modules/architecture/examples/*.csv`, which the consumer-term check does not read; the check reads them too. Undo: revert the fix commit.
- Under the floor · stage 1 · `test_no_old_module_paths.py` scans only `docs/`, not `architecture/`, for named test paths. Review.
- Under the floor · stage 1 · the overview's `:page-checked:` did not move though sections were added. Review.
- Under the floor · stage 1 · `decisions/index.adoc` links the overview through its own old address (`xref:ROOT:architecture/index.adoc#decisions-taken`). Review.
- Under the floor · stage 1 · module `architecture` and `ROOT`'s `architecture/` folder publish into one URL folder; a page of the same name would collide and no check sees it. Review.
- Under the floor · stage 1 · `tests/changed.py` maps no test to a change under `architecture/` (it falls back to the fast lane). Review.
- Under the floor · stage 1 · `check_docs.py` skips an `xref:` that names its own component (`xref:rdf-persistence:…`), before or after this stage; no page uses the form. Tester, task 1.1.
- D-22 · stage 2 · `_DROP_DEPENDENT_RECORDS` is now a plain template formatted with `MARKED`, not an f-string with `nosemgrep`: Semgrep ignores a comment placed before a multi-line f-string and one inside it would be query text; the query text is byte-identical. Undo: restore the f-string.
- D-23 · stage 2 · the stage branch is `feat/architecture-records-adoption-2`: the dispatch named it, beside stage 1's; `meaningfy-git-workflow` says `feature/`. Undo: none after the merge.
- D-24 · stage 2 · deep review (correctness, design, security) since RISK-4 names this stage; the design lens ran on the session's model, the navigator hook refused Opus. Undo: rerun the design lens.
- D-25 · stage 2 · the tester ran once, after all tasks, not right after task 2.4: comment and type sweeps, no task depends on its findings. Undo: none needed.
- D-26 · stage 2 · task 2.5 also silenced two lines in `test-control/`: its done-when counts that folder. Undo: drop the two comments.
- D-27 · stage 2 · `make check-all` runs on the final head after the reviews, so the reviewers read the builders' task gates only: the dispatch asks for one run on a loaded machine. Undo: none needed.
- D-28 · stage 2 · under the floor, not fixed (no Critical): (1) `access/adapters/jwks.py` `_refresh` does not catch `KeyError`, so a key set without `"keys"` escapes instead of `IdentityUnavailable`; present before this stage, needs its own test-first fix; (2) the CHANGELOG entry omitted the `dict[str, Any]` arguments task 2.3 gave some generator `testkit` methods (closed by D-30); (3) the reason in `templates/pydantic/attribute.py.jinja` is a Jinja comment, so generated `# type: ignore[assignment]` lines carry none. In #1235.
- D-29 · stage 2 · GitNexus `detect_changes` rates the stage CRITICAL (315 symbols, 164 files); taken as the breadth of a sweep, not a behaviour risk: the tester's syntax-tree comparison found only annotations, comments, typing imports and D-22. Undo: none needed.
- D-30 · stage 2 · the verifier failed task 2.8: public names typed in this stage were missing from the CHANGELOG; fixed in one pass from an inventory of changed annotations. Undo: none needed.
- D-31 · stage 2 · a full gate takes over two hours on this loaded machine, past the lead's command limit, so it runs in parts. Undo: run `make check-all` in one piece.
- D-32 · stage 2 · stage 1 merged while the gate ran. On the merged head only what its changes can break runs again (`check-quality`, `check-map`, `test-unit`), with `test-containers`; `check-example`, the client, UI, generator and feature lanes stand from `ffb0c7c41`: stage 1 changed docs, the docs tools, their two unit tests and `scripts/quality/`, which no target runs yet. Undo: run `make check-all`.
- D-33 · stage 3 · replaces the pins of D-7: `QUALITY_VERSION = v5.3.0` and `OPENSPEC_VERSION = 2.4.2`. The repository already runs OpenSpec 2.4.2, and `check-setup` compares with the current release, 5.3.0; between 5.2.0 and 5.3.0 only `check_port_contracts.py` differs among the copied scripts, so it is copied again. Undo: set the older pins.
- D-34 · stage 3 · `check-setup` now also asks for `development-style.toml`, `scripts/quality/check_style.py` and `scripts/quality/style-gate.tsv`, which 5.1.0 did not have. They are added, with the style `engineered` (what a repository without a record counts as), and the existing target `check-style` calls the script, since the template's target of that name would replace ours. Undo: drop the three files and the line.
- D-35 · stage 3 · deep review (correctness, design, security) and the adversarial tester: RISK-6 to RISK-8 name this stage, and the new targets download and run tools, a security surface. Undo: none needed.
- D-36 · stage 3 · builders work one after another in the stage worktree, bundled 3.1 to 3.4, 3.5 with 3.8, 3.6 with 3.7; only 3.9 and 3.10 run beside the first bundle, since they share no file with it. No Serena and no impact at stage start, as D-16 and D-17. Undo: none needed.
- D-37 · stage 3 · the merge follows the dispatch, `gh pr merge` without `--admin`, not rule P-0013; the hand-over lists the owner's confirmation for stage 4 under Open, which `merge-ready.sh` refuses, so its other conditions are checked by hand. Undo: none needed.
- D-38 · stage 3 · the gate files, configs and suppressions this stage changes, as D-8 asks: `Makefile`, `test-targets.mk`, `mypy.ini`, `.semgrepignore`, `.github/workflows/ci.yaml`, `development-style.toml`, `scripts/quality/check_port_contracts.py`, `scripts/quality/check_style.py`, `scripts/quality/style-gate.tsv`, and one reason each in `rdf_persistence/testkit/fake_store.py` and `rdf_persistence/testkit/store_conformance.py`. Each makes a check stricter or adds one; no path under `architecture/` changes. Undo: revert the stage.
- D-39 · stage 3 · `make check-architecture` sets `PYTHONPATH` to `test-control`, because the CI job `artefacts` installs no workspace member. Undo: install the member in that job.
- Under the floor · stage 3 · `make check-layout` also reads git-ignored folders: a foreign source tree unpacked under `temp/` fails it. The rule file is skillery's; delete such a tree before the gate. Builder, task 3.5.
- D-40 · stage 3 · the review and the tester found nothing Critical: no complete query in the packages is built from raw input, and each gap below needs either skillery's change or a value typed by the developer. Nothing is fixed; the tester's failing cases stay as strict `xfail`s naming #1235, so each turns red when its cause is fixed. The two skips in `tests/unit/tooling/test_shared_checks_attacks.py` are kept: they hold only where the shared tools are not fetched into `.quality/`. Undo: fix the finding and drop its mark.
- D-41 · stage 3 · the verifier's three findings are records, fixed once: the commit of this line names the gate files with `D-8`, as `design.md` asks, and the PR body gains its result lines and the suppressions count. Undo: none needed.
- D-42 · stage 3 · accepted Critical, found by the first full gate (`1b2d3d1dc`, 2 h 9 min, every other check green): `check-example` creates `examples/toy-library/.venv` and `check-layout` then read it, so `make check-all` could never pass. A project config, `.ls-lint.yml`, passed beside skillery's, ignores `examples/*/.venv` and nothing else. After `develop` was merged in, two suppression reasons in `graphql_calls.py` and `surface_reads.py` took the ` -- ` form the gate asks for. The gate runs with `BASE=origin/develop`, because the shared local `develop` is behind. Undo: drop the file once skillery's config ignores nested environments.
- Under the floor · stage 3 · the shared Semgrep rule `mfy-sparql-built-from-strings` misses a string-built `DELETE WHERE`, `DELETE DATA` or `ASK` whose variable stands right after the brace. The rule is skillery's. Tester.
- Under the floor · stage 3 · the `Makefile` passes `BASE` and `CHANGE` unquoted, so the shell runs a command typed into them; CI sets `BASE` from a branch filtered to `develop`. Tester, security review.
- Under the floor · stage 3 · `make check-all CHECKS=` runs no listed check and still says it passed; only an override on the command line does this. Tester.
- Under the floor · stage 3 · `check_style.py` exits 0 for a root folder that does not exist; the `Makefile` passes none. The script is skillery's. Tester.
- Under the floor · stage 3 · `check-all` runs the cheap checks after `check-map`, the example and the client and UI tests, so a style or type error shows late, and `lint` and `check-spec` run twice. Task 3.6 names this order. Correctness and design reviews.
- Under the floor · stage 3 · the `make check-all` row of `develop/index.adoc` repeats the lists of the `Makefile`. Design review.
- Under the floor · stage 3 · skillery is fetched by tag, not by commit, and `semgrep` is installed without a hash lock. Security review.
- Under the floor · stage 3 · the job `artefacts` keeps the read-only checkout token on disk and uses `setup-uv@v7` where the other workflows use `@v6`. Security review.
