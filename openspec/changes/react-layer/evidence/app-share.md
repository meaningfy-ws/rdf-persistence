# App share (task 3.2)

`wc -l` over `tests/fixtures/library/web/src/app/` at the end of task 3.2 (the bespoke pages are
stubs of 4 lines each; tasks 3.3 to 3.5 fill them, and 3.6 recounts).

| File | Lines | Kind |
|---|---:|---|
| `resources.ts` | 27 | registry |
| `filters.ts` | 5 | registry |
| `pages.tsx` | 138 | generic pages (list, new, detail, edit, home, links) |
| `Layout.tsx` | 39 | layout |
| `main.tsx` | 73 | wiring (client, query client, router, provider, the extra links by class) |
| `ScanUpload.tsx` | 4 | bespoke (stub, S2) |
| `Assignees.tsx` | 4 | bespoke (stub, S4) |
| `Export.tsx` | 4 | bespoke (stub, S6) |
| **Total** | **294** | |

By kind: registry 32, generic pages 138, layout 39, wiring 73, bespoke 12 (stubs).
