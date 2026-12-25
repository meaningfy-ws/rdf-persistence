# Acceptance: assurance-retrofit

Date: 2026-12-25. Verdict: **accepted**.

The owner's answer, in full, on item 235, "assurance-retrofit: accept or reject (close PR 1243)":

> accept assurance-retrofit

What was shown: [`acceptance-report.md`](acceptance-report.md), covering stages 1 to 5 (PRs #1224,
#1227, #1230, #1236, #1239), with the demo in [`demo.md`](demo.md): each of the four rules broken on
purpose, and its tests failing every time.

The owner added no exception and no comment. The report's section 4 also asked which merge policy
holds from now on (merge on the local checks, or wait for CI); the answer does not say.

Two follow-ups stay outside this change, each its own change: the failing assurance check (D-23) and
the `vet_root` defect (D-19).
