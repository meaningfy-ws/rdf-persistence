# Q&A record: testkit-store-hook

> Secondary input, never groomed or deleted. Questions from `seed.md`; answers relayed by the
> coordinator from the developer on 2026-11-28.

## Round 1 (2026-11-28)

- **Q-1** The hook's form: (a) `after_read(iri, callback, *, nth=1)`, (b) a generic
  `after(operation, callback, nth, matching)`, (c) both. Recommended (a).
  **Answer:** (a). Recorded in DEC-1.
- **Q-2** An unfired hook: (a) not reported, (b) a returned handle with `fired`, (c)
  `assert_hooks_fired()`. Recommended (a).
  **Answer:** (a). Recorded in DEC-7.
- **Q-3** The release: (a) its own MINOR, (b) bundled with `kit-api-gaps`. Recommended (a).
  **Answer, differently:** "we do not care, it will be released opportunistically on the first
  occasion": no release of its own; it ships in whichever release comes next. Recorded in DEC-8;
  task 1.5 cuts no release.

## Scenario sign-off

The developer signed off the scenarios of `specs/rp-testkit/spec.md` on 2026-11-28.
