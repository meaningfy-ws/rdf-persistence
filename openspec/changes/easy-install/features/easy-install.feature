Feature: A developer installs a released toolkit beside what they already use
  As an application developer
  I want the toolkit to accept the library versions my project has, and one install instruction
  So that I reach the first line of code without changing my project

  # Stage 1. Automated: unit tests and the two nightly runs (tasks 1.1 to 1.3)

  # spec: rp-release / The libraries an application shares are ranges, tested at both ends / a lower end that is not tested
  Scenario: A lower end that is not tested
    Given the toolkit installed with every range at its lowest version
    When an installed library is not at its declared lower end
    Then the package test fails and names the library, the declared lower end and the installed version

  # spec: rp-release / The libraries an application shares are ranges, tested at both ends / a new release of a library breaks the toolkit
  Scenario: A new release of a library breaks the toolkit
    Given a library's new release with which a test fails
    When the nightly runs with every range at its newest version
    Then that run is red and its log lists the installed versions

  # spec: rp-developer-checks / Shards are balanced on durations the nightly keeps fresh / a version-set shard
  Scenario: A version-set shard
    Given durations saved by an earlier nightly
    When a version-set job of the nightly starts
    Then it splits on the committed durations, as every other shard of its set does

  # spec: rp-file-store / The S3 store needs the extra `s3` / the S3 store without the extra
  Scenario: The S3 store without the extra
    Given the toolkit installed without the extra "s3"
    When an application imports "S3FileStore"
    Then an import error names "rdf-persistence[s3]"

  # Stage 2. Automated: unit tests of the checks and of the workflow's shape (tasks 2.2 and 2.3)

  # spec: rp-developer-checks / Every install instruction names the current release / a version left behind
  Scenario: A version left behind
    Given the version file holds "0.46.0" and the README's instruction names "v0.45.0"
    When the documentation check runs
    Then it fails and names the README, "0.45.0" and "0.46.0"

  # spec: rp-developer-checks / Every install instruction names the current release / a page that installs a branch
  Scenario: A page that installs a branch
    Given a page that installs the toolkit from the branch "develop"
    When the documentation check runs
    Then it fails and names the page

  # spec: rp-developer-checks / Every install instruction names the current release / a literal tag on a page
  Scenario: A literal tag on a page
    Given a page with "rdf-persistence@v0.45.0" in an install command
    When the documentation check runs
    Then it fails and names the page and the attribute to use

  # spec: rp-developer-checks / Every install instruction names the current release / every instruction in step
  Scenario: Every instruction in step
    Given every instruction names the version of the version file
    When the documentation check runs
    Then the install check passes

  # spec: rp-release / Each release publishes its documentation / a push that releases nothing
  Scenario: A push that releases nothing
    Given a commit that creates no release
    When the release workflow runs
    Then the publishing job is skipped
