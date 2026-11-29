# TC-8: what the freshness check costs per pytest session

Measured by the lead on 2026-11-28, on the change's worktree at `5b7ebb00`, while a `make
test-seed` was running on the same machine (loaded). In process: ten calls of the plugin's
per-project report on the root `pyproject.toml`, after one import.

| Measure | Value |
|---|---|
| Import of `rdf_persistence_generation.testkit.freshness` | 0.60 s |
| Check, median of 10 | 1.31 s |
| Check, minimum | 0.78 s |
| Check, maximum | 2.26 s |

The plugin checks two projects (`pytest.ini` `rp_generate_projects`: the root and the library
fixture), so a session pays this about twice. Every value is far above the 0.3 s bar of DEC-7,
so task 1.4 goes ahead with code. No idle measurement was taken: the machine is shared and never
idle during sessions, and the loaded figure is the one agents pay.
