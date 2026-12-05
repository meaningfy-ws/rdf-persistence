@manual
Feature: The PR gate and the nightly shards after faster tests and CI lanes

  Scenario: the PR gate's wall time
    Given the first 10 green CI runs of pull requests that change code after stage 1 merged
    When the lead measures each run's wall time with the command of the plan
    Then the median is 7.0 minutes or less

  Scenario: balanced nightly unit shards
    Given the second nightly run of task 1.9
    When the lead reads the pytest time of each unit shard
    Then the slowest shard takes at most 1.3 times the fastest
