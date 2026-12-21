# Acceptance report: react-layer-follow-ups

## 1. In short

An application page built on the toolkit's React layer no longer has to work around it. It gets the
layer's own client and a refresh helper instead of building a second client and copying internal
cache keys. A write rereads only what it can change. The live-update stream reconnects with a growing
delay instead of giving up after one retry. A refused write reads the same on every screen, and a
workflow state shows by its name. The delete dialog and reference buttons show labels, a file can be
downloaded from the detail page, and each comment shows who wrote it, when, to whom and what it
refers to; the composer lets the writer pick the audience and add references. Eight open issues are
covered (#1008, #1009, #1011, #1012, #1015, #1017, #1018, #1022). No server change.

## 2. What was done

- **Stage 1, refresh and client plumbing** (PR #1152): the client hook `useRpClient` and the helper
  `useRefresh`; per-write refresh; reconnect with backoff; one refusal component; the state's name.
- **Stage 2, the panels** (PR #1158): referrer and reference labels, Download, comment metadata,
  the composer's audience and references, and the docs for both stages in the layer's reference page.

## 3. How it was done

Each task was written test first as a Vitest component test over the toy application's copy of the
layer, built by one agent at a time, then checked by the full local gates (`make check-all`), one
review pass per stage (two at the end: correctness and design) and a fresh checker. Only Critical
findings were fixed.

## 4. Decisions to vet

All are in `evidence/decisions-log.md`, *Delivery decisions*; none changes the plan's scope.
- Review findings below Critical were not fixed and are kept there (stage 1 review, epic-end review);
  the most useful to fix later: a 401 on Download does not call the app's sign-out hook, and the
  object URL is revoked straight after the click, which some browsers may cut short. Recommendation:
  fix both with the next layer change.
- Two existing UI tests read text the layer now changes (the state's name; the delete dialog's
  referrer buttons) and were updated, as the plan foresaw for the first. Recommendation: accept.
- Fourteen scenarios of this change had no test marking them in the scenario map; they now do,
  two by the nearest existing test (the "service comes back" scenario uses the five-failure backoff
  test). Recommendation: accept.
- Stage 1's last full-gates run met the shared test queue and timed out; the failing lane was re-run
  alone and passed (stated in PR #1152).

## 5. Demo and assessment

Offered, below LARGE appetite; not run by hand. What ran instead: every scenario of the change is
covered by a Vitest component test (including the fallbacks: no label, no author name, no `content`
route), and the toy application's browser journeys (`make test-ui`, 28 tests) pass against the
changed layer. Against the success lines in `proposal.md`: each issue's "Done when" passes as a
component test, and the existing form, detail, panels and live tests stayed green unchanged except
the two live cases the plan said to rewrite. Verdict: pass.

## 6. Measurements

No measure defined beyond the tests above.

## 7. Left open

- The eight issues are answered with the release, not now; nothing was sent outside the repository.
- The live stream has no cap on reconnect attempts (accepted risk RISK-4).
- The toy keeps its own file-download page, which now duplicates the layer's Download.
- The toy's Assignees page still uses the query client for its own "assignments" read.

## 8. Your answer

Reply `accept react-layer-follow-ups` or `reject react-layer-follow-ups: <what is wrong>`.
