> Derives from: EPIC `family-filters-follow-ups` (proposal.md), issue #587. Decisions: F-W1 (owner,
2026-11-30), the findings of `replace-keeps-its-class` listed under its floor.

Every code task: the failing test first; builders run only the test files they edit and
`make lint check-quality` once (P-0049); the lead runs `make check-all` once.

## 1. Listing and OpenAPI (builder A)

- [x] 1.1 F-W1: the class's own listable slots always kept, typed by the class; DEC-7 for
  descendant-only names. Test: "the class's own slot stays filterable".
- [x] 1.2 F-S22 cache `Listings._family` per class; F-S24 the `family_listable_slots` docstring.

## 2. Writes and their tests (builder B)

- [x] 2.1 S2-W2 a replace of an unknown magazine answers 404 before the body is parsed.
- [x] 2.2 S2-W3 the batch replace rows assert `results[0].status` and the refused index.
- [x] 2.3 S2-S1 T8 through a public route: a replace on books opens no extra session.
- [x] 2.4 F-S21 `_replace_class` hands its read graph to the transformer, so a family replace with
  a transformer reads the stored graph as one without (tested).
- [x] 2.4b A batch plans its replaces' class reads in one session. Not done here, moved to #594:
  `_plan` opens the transformer's session per operation, so one planning session would nest
  sessions and hold one across every operation's validation; a design question.
- [x] 2.5 S1-W6 one `Documents` method chooses the rendered class for the three entrypoint sites.
- [x] 2.6 S2-S2 `http-api.adoc`: "a JSON body with no `type`".

## 3. Generator and schema layer (builder C, own worktree, `make generate`)

- [x] 3.1 One family helper in `schema_structure.py` with one mixin rule; its six callers use it
  (D-15, F-W20, F-W23, F-S1).
- [x] 3.2 F-S23 `families()` computed once per generator run.
- [x] 3.3 D-27 the generator bootstrap: the two-step order in `develop/generator.adoc` (or a first
  pass in `make generate`).
- [x] 3.4 S1-W5 a make target that refreshes the term-models listing golden.

## 4. Lead

- [x] 4.1 Merge, `make check-all`, one review pass, the fix pass, archive with the PR, close #587.
