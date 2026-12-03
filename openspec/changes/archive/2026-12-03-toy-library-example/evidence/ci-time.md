# CI time of job "example" and the scratch red run (task 1.6, RISK-4)

Recorded by the lead on 2026-12-03, PR #743 (`feat/toy-library-example`, head `171f6bc85`).

| Run | Job | Started | Completed | Time | Result |
|---|---|---|---|---|---|
| First, cold (no cache under `cache-suffix: example`) | [144508812705](https://github.com/meaningfy-ws/rdf-persistence/actions/runs/47177922925/job/144508812705) | 18:48:23Z | 18:49:01Z | 38 s | pass |
| Second, warm (the job re-run on the same commit) | [144517763053](https://github.com/meaningfy-ws/rdf-persistence/actions/runs/47177922925/job/144517763053) | 19:01:38Z | 19:02:13Z | 35 s | pass |

Budget: 3 min cold. Both runs are well within it; RISK-4 does not apply, no cache change needed.

## Scratch run: a toolkit change that breaks the tutorial

Draft PR #745 (`scratch/toy-example-red`, off the PR) renamed both `…/transitions` paths in
`rdf_persistence/api/entrypoints/router.py` to `…/moves-to`. Job "example"
([144515851141](https://github.com/meaningfy-ws/rdf-persistence/actions/runs/47179876477/job/144515851141),
35 s) turned red with:

```
check-example: try_it.py: line 3: expected 'ada: in_review 200', got 'ada: in_review 404'
make: *** [Makefile:381: check-example] Error 1
```

This is the design's worked example word for word. PR #745 was closed and its branch deleted.
