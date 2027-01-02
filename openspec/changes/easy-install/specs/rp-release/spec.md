## ADDED Requirements

### Requirement: The libraries an application shares are ranges, tested at both ends

`pyproject.toml` SHALL declare a library that applications also use as a range, without an upper end
except where a break is known. Every exact pin SHALL have its reason beside it. The nightly workflow
SHALL run the unit, feature and generator lanes with every range at its lowest version, and again
with every range at the newest version the other pins allow, without changing the committed lock
file. The lowest run SHALL fail when an installed version is not the declared lower end.

#### Scenario: a project that holds another FastAPI
- **GIVEN** a project that requires a FastAPI inside the range, other than the one in our lock file
- **WHEN** the toolkit is added to it
- **THEN** both install without an override, and the project keeps its FastAPI

#### Scenario: a project below the range
- **GIVEN** a project that requires a FastAPI below the lower end
- **WHEN** the toolkit is added to it
- **THEN** the installer finds no solution and names `fastapi`, and nothing is installed

#### Scenario: a lower end that is not tested
- **GIVEN** a range whose lower end another pin of the toolkit does not allow
- **WHEN** the lowest run of the nightly workflow executes
- **THEN** it fails naming the library, the declared lower end and the version installed

#### Scenario: a new release of a library breaks the toolkit
- **GIVEN** a library's new release with which a test fails
- **WHEN** the newest run of the nightly workflow executes
- **THEN** the run is red, and its log lists the installed version of each library

### Requirement: Each release publishes its documentation

When a release is created, the release workflow SHALL build the Antora site from the release's tag
and publish it to GitHub Pages at `https://meaningfy-ws.github.io/rdf-persistence/`. The site SHALL
show the released version and SHALL hold that version only. A failure to publish SHALL leave the
tag, the GitHub Release and its files as they are. No other event SHALL publish the site.

#### Scenario: a release publishes the site
- **GIVEN** the release PR for `0.46.0` is merged and GitHub Pages is switched on
- **WHEN** the release workflow finishes
- **THEN** the site at the address shows `0.46.0`, and its install instruction names `v0.46.0`

#### Scenario: a push that releases nothing
- **GIVEN** a commit on `develop` that creates no release
- **WHEN** the release workflow runs
- **THEN** the site is neither built nor published

#### Scenario: publishing fails
- **GIVEN** a release while GitHub Pages is off
- **WHEN** the release workflow runs
- **THEN** the publishing job fails, and the tag, the GitHub Release and its wheels are there
