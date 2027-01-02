@manual
Feature: The demos of easy-install, run by a person
  As the owner
  I want to install the toolkit as an outside developer does
  So that I see that it works beside an existing project

  # Stage 1: the wheel built from the stage's branch stands for the release that does not exist yet.

  # spec: rp-release / The libraries an application shares are ranges, tested at both ends / a project that holds another FastAPI
  Scenario: A project that holds another FastAPI
    Given a new project that requires "fastapi<0.162" and the files of "examples/first-api"
    When the wheel built from the branch is added with "uv add" and "try_it.py" runs
    Then the output equals "try_it.expected" and the project still holds its FastAPI

  # spec: rp-release / The libraries an application shares are ranges, tested at both ends / a project below the range
  Scenario: A project below the range
    Given a new project that requires a FastAPI below the lower end
    When the wheel built from the branch is added with "uv add"
    Then uv finds no solution, names "fastapi" and installs nothing

  # spec: rp-file-store / The S3 store needs the extra `s3` / a service without files and without the extra
  Scenario: A service without files and without the extra
    Given the project of the first scenario, which does not name the extra "s3"
    When its service starts and answers a request
    Then it works, and "boto3" is not in the list of installed packages

  # Stage 2, on the site built locally from the branch. No release is needed.

  Scenario: The site built from the branch
    Given the site built with "make install-antora build-docs" and served with "make preview-docs"
    When the reader opens the start page, then "Install and lay out the application"
    Then the navigation shows the version of "VERSION" and the instruction names the same tag
    And the README's instruction, copied into a new project, installs that release

  # Observed at the first release after stage 2, when the owner says yes to that release.

  # spec: rp-release / Each release publishes its documentation / a release publishes the site
  Scenario: The first release publishes the site
    Given GitHub Pages is switched on and a release is made
    When the reader follows the README's link
    Then the site opens at "https://meaningfy-ws.github.io/rdf-persistence/" and shows the released version
    And its install instruction names the release's tag

  # spec: rp-release / Each release publishes its documentation / publishing fails
  Scenario: Publishing fails
    Given a release whose publishing job failed
    When the reader opens the GitHub Release
    Then the tag and its wheels are there, and a rerun of the failed job publishes the site
