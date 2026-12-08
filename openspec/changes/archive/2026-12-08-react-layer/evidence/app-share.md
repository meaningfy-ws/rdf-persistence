# App share (task 3.2, recounted at task 3.6)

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

## Final count (task 3.6)

`wc -l` over the same folder after tasks 3.3 to 3.5 (2026-12-08), counting with
`grep -vc 'tag::\|end::'`. The count leaves out the tag comment lines that task 3.7 adds for the
docs (`// tag::x[]`, `// end::x[]`); there were none when it was counted, so the two counts agree.

| File | Kind | 3.2 | Final | Delta |
|---|---|---:|---:|---:|
| `resources.ts` | registry | 27 | 27 | 0 |
| `filters.ts` | registry | 5 | 5 | 0 |
| `pages.tsx` | generic pages | 138 | 138 | 0 |
| `Layout.tsx` | layout | 39 | 39 | 0 |
| `main.tsx` | wiring | 73 | 77 | +4 |
| `ScanUpload.tsx` | bespoke (S2) | 4 | 86 | +82 |
| `Assignees.tsx` | bespoke (S4) | 4 | 60 | +56 |
| `Export.tsx` | bespoke (S6) | 4 | 42 | +38 |
| **Total** | | **294** | **474** | **+180** |

| Kind | 3.2 | Final | Delta |
|---|---:|---:|---:|
| registry | 32 | 32 | 0 |
| generic pages | 138 | 138 | 0 |
| layout | 39 | 39 | 0 |
| wiring | 73 | 77 | +4 |
| bespoke | 12 | 188 | +176 |

- `main.tsx` +4: the scan's "Content" link (3 lines, as the `detail` links became an object of two
  rows) and the `scans/:id/content` route, for S2's `ScanContent`.
- `ScanUpload.tsx` 86: the upload page 50 lines, `ScanContent` (the scan's content as a download,
  which `ResourceDetail` does not offer) 24, imports and the page's own typed client 11, a blank
  line 1.
- Each of the three bespoke files builds its own `createRpClient` with its own token reader, since
  the layer gives no hook to the provider's client (open issue in tasks.md).
- The generic part (registry, generic pages, layout, wiring) is 286 of 474 lines (60%), unchanged
  by stories S2 to S6 but for the 4 wiring lines; the bespoke part is 188 (40%).
