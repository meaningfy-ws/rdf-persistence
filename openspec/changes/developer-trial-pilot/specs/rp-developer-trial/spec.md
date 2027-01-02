## ADDED Requirements

### Requirement: A trial gives the developer the task, the pages and the toolkit only

A trial SHALL run in a container that holds the task text, the built documentation and the installed
toolkit of one release, and that reaches the model through the gateway and nothing else. A task that starts
from an application SHALL find it there; the larger task SHALL start from an empty folder.

#### Scenario: The session is closed

- **WHEN** a session tries to reach the internet, a program on the maintainer's machine, the hidden check and the login
- **THEN** none of them can be reached
- **AND** the model still answers through the gateway

#### Scenario: Opening the source is noticed

- **WHEN** the agent runs a command that reads the installed code of the toolkit
- **THEN** the trial is marked as one that may have opened the source

#### Scenario: The larger task starts from nothing

- **WHEN** a trial of the larger task is prepared
- **THEN** its folder holds no project, no model and no application

### Requirement: A hidden check decides by what a client sees

After the session has ended, a check that the developer never saw SHALL decide "done" or "not done" from
HTTP answers alone. It SHALL pass on our own solution of the task and fail on its starting point, and
this SHALL be provable without a model.

#### Scenario: The checks are proven without a model

- **WHEN** the maintainer runs the proof
- **THEN** each check passes on our solution
- **AND** each check fails on the starting point at the step that the task adds

#### Scenario: Any refusal that stores nothing is right

- **WHEN** the wrong caller writes a depot and gets any client error, and nothing is stored
- **THEN** the check counts the write as refused

#### Scenario: A rule that blocks too much is not done

- **WHEN** the application also refuses tools from a caller who may write them
- **THEN** the check says "not done"

#### Scenario: A role that may too much or too little is not done

- **WHEN** one of the three roles of the larger task can read, write or comment otherwise than the task text says
- **THEN** the check says "not done"

#### Scenario: A comment shows its text and its writer

- **WHEN** two people comment on one record of the larger task
- **THEN** the check says "done" only if a reader of that record sees exactly their two texts, each with its writer

### Requirement: No trial passes an approved limit

A trial SHALL start only with an approval record, and only if what is left of the whole limit covers the
limit of one trial. The gateway SHALL refuse a request that could pass the limit of the trial before it
is sent. A trial whose cost is not known SHALL be charged its full limit. Each round SHALL be told which
tasks it may pay for.

#### Scenario: Nothing starts without approval

- **WHEN** a trial is asked for without an approval record
- **THEN** no container starts and nothing is charged

#### Scenario: Too little is left

- **WHEN** 27.10 of 30 USD are charged and a trial may cost 3 USD
- **THEN** the trial does not start

#### Scenario: The limit of a trial is reached

- **WHEN** the next answer could pass the limit of the trial
- **THEN** the request is refused before it is sent
- **AND** the trial is recorded as not done, with its cost

#### Scenario: A run breaks off without a cost

- **WHEN** the runner stops in the middle of a trial
- **THEN** the full limit of that trial stays charged

#### Scenario: Only the named tasks are paid for

- **WHEN** a round is asked for with some of the tasks
- **THEN** a trial of each named task that still misses one starts, and of no other task
- **AND** a round without the names of its tasks starts nothing

### Requirement: Every trial is recorded with fixed fields

Every trial that started SHALL stay in the record. A counted trial SHALL have the same text, start, check,
release and model as the rehearsal of its task. The record SHALL hold fixed fields only, and the full
session records SHALL stay outside the repository.

#### Scenario: A changed task needs a new rehearsal

- **WHEN** the text of a task changes after its rehearsal
- **THEN** no counted trial of it starts before a new rehearsal
- **AND** counted trials made before the change no longer count

#### Scenario: A trial stopped by time is not dropped

- **WHEN** the time limit stops a session in the middle of an answer
- **THEN** the trial is recorded as not done, and not as broken

#### Scenario: A shortened record stops the pilot

- **WHEN** the copy in the repository holds a trial that the record does not hold
- **THEN** no trial starts

#### Scenario: Free text cannot enter the record

- **WHEN** a line with a field outside the fixed ones is written
- **THEN** it is refused
