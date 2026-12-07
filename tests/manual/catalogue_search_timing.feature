@manual
Feature: The one-off measurement of search and lookup (search, DEC-12)
  Run by the lead on an idle machine with the fuseki test container up; no step definitions.

  # spec scenario: the search and lookup times, measured once (rp-catalogue)
  Scenario: the probe's rows and verdict are recorded
    Given the fixture of 1,226 aggregates and one ten times its size
    When the lead runs openspec/changes/search/evidence/probes/probe_search_timing.py
    Then the probe's rows and verdict are recorded in evidence/search-timing.md
