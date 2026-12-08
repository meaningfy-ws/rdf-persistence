## ADDED Requirements

### Requirement: The client is written to the folder its entry names

When a generation entry sets `typescript-client` to a folder path, `rp-generate` SHALL write
`rp_client.ts` (and `rp_react/` when `react-layer` is set) into that folder, importing `Problem` from
the toolkit-typescript folder; `true` SHALL keep today's placement (DEC-1).

#### Scenario: a server-only folder
- **GIVEN** an entry with `typescript-client = "web/src/adapters/api/generated"`
- **WHEN** `rp-generate` runs
- **THEN** `rp_client.ts` is in that folder, the entry's type folder holds no runtime import, and
  `tsc --strict` passes on the type folder without the front end's `node_modules`

#### Scenario: today's placement kept
- **GIVEN** an entry with `typescript-client = true`
- **WHEN** `rp-generate` runs
- **THEN** `rp_client.ts` is written where it was before
