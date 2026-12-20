# #950 feat: serve the collaboration features deferred until a story asks

**Why.** `split-the-api-kit` served threads, assignees, files and dumps, and left out what no
story needed yet or what the library cannot do yet (its DEC-6 and rabbit-holes). Each item waits
for a story or for the library; this issue keeps them in one place.

**What.**

- [ ] Anchored comments (`oa:Selector`, F-P5-007): the comment route takes a selector once the
  library does. Why: S3's anchoring stays missing.
- [ ] Routes for the sweep and application data, if a story asks (DEC-6). Why: R-0021.
- [ ] The service agent's provenance on a comment or upload (`enforcement-in-the-core` open issue):
  B8 needs it. Why: the activity names the user only.

From: split-the-api-kit (archived)


