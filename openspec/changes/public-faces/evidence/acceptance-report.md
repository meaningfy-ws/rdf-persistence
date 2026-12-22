# Acceptance report: one public face for the library, one for the service kit

Change `public-faces`, written 2026-12-22 for the owner.

## 1. In short

The package's top level mixed two sets of names: those of the storage library and those of the
service kit (the part that serves a model over HTTP). They now have one place each: the library at
`rdf_persistence`, the service kit at `rdf_persistence.api`. A first project also no longer needs to
define roles before its first call: the `rules` argument of `install_service` may be left out. The
first change breaks existing code and the second does not.

## 2. What was done

- **Stage 1** ([#1175](https://github.com/meaningfy-ws/rdf-persistence/pull/1175)): the 21 service
  names left the top level, with no alias. The code generator imports each class from the place that
  exports it, so a consumer must regenerate its code once. The test helpers (`testkit`) no longer
  import the service kit, and loading the library alone loads no web framework.
- **Stage 2** ([#1177](https://github.com/meaningfy-ws/rdf-persistence/pull/1177)): with `rules`
  left out, the role that creates a tenant may do every action on it and nobody else is named. A
  warning is logged at start-up. The first tutorial and example lost their role step. The change log
  lists the breaks of both stages.

## 3. How it was done

Each face declares its names once, in one table, and tests hold the table, the published list and the
editor's imports together. An architecture check forbids the test helpers to import the service kit.

## 4. Decisions to vet

You delegated the design choices while this was being shaped. You have already confirmed the change of
size to two stages, the cuts, and that consumers regenerate. Please confirm the rest.

| Decision | Consequence | Recommendation |
|---|---|---|
| The service kit's face is `rdf_persistence.api`, chosen by where a name is defined. | A settings class that the library also reads sits on the service face. | Keep. |
| Moved names keep no alias at the old place. | Old imports fail at once; the change log gives each new line. | Keep. |
| The default rules give the creator role all five actions, including annotate. | A deployment that forgets `rules` grants its creator role everything on its own tenant, and only a warning says so. | Keep. |
| Both stages ship in one release. | A consumer changes its set-up code once. | Keep, and release soon (see section 7). |
| Three rules that must always hold were never confirmed: a public name is on one face only; the test helpers never import the service kit; the default rules name the creator role only. | They are tested today as written. | Confirm. |
| During delivery: two generated classes not on the service face are still imported from the top level. | This works, but no test covers it. | Keep, and add the test. |
| During delivery: the architecture check ignores three imports that only the type checker reads. | The check does not see those three lines. | Keep. |
| During delivery: stage 2 skipped the code-graph impact analysis. | Its one signature change was checked by tests and review only. | Accept. |

## 5. Demo and assessment

Run on 2026-12-22 on `develop` at `87d99454d`, with in-memory fake stores.

| What was run | What was seen | Result |
|---|---|---|
| The toy-library and first-project examples (`make check-example`) | Both passed. The first project has no roles file and passes no `rules`; it creates a library (201), creates a book (201) and reads it back (200). | Pass |
| Import the library, then the service face | The web framework is not loaded by the library; 181 library names, 21 service names; none of the 21 is importable from the top level. | Pass |
| The architecture check (`make check-architecture`) | 63 rules kept, none broken, including the one for the test helpers. | Pass |
| The default-rules tests | 5 passed. | Pass |

Not run: the demo against a real triple store.

## 6. Measurements

| Target | Measured |
|---|---|
| No service name importable from the top level | 0 of 21 |
| No test-helper module imports the service kit | None; the architecture check holds it |
| A first project serves with no roles file and no `rules` | Yes |
| The first tutorial loses its role step | Yes |

## 7. Left open

- **One new specification scenario has no test marked against it** ("the testkit and the api"):
  `make check-map CHANGE=public-faces` fails. The architecture check enforces the behaviour, but the
  change cannot be archived until a test carries the marker. Recommendation: add it after you accept.
- **No release yet.** The nightly "example-release" check stays red until the next release, because
  the example now uses a name that version 0.41.0 does not have.
- Seven minor review findings from stage 1, including the two above on tests, are in
  [#1174](https://github.com/meaningfy-ws/rdf-persistence/issues/1174).
- Issues #860 and #782 are closed. [#946](https://github.com/meaningfy-ws/rdf-persistence/issues/946)
  stays open for the work you cut; its "name lists" box is still to be ticked when this is archived.

## 8. Your answer

Reply `accept public-faces` or `reject public-faces: <what is wrong>`.
