## MODIFIED Requirements

### Requirement: Accounts are administered through the identity port

The identity port SHALL find an account by exact email, list accounts, disable and re-enable an
account, grant and remove a global role, and read the display names of accounts by their ids in
one call; the Zitadel adapter SHALL implement exactly these. A display name SHALL be the name the
provider keeps for display (a person's display name, a machine account's name), never the login
name or the email; an id the provider does not know SHALL be left out of the answer. A kit built
without an identity SHALL raise `IdentityNotWired` for the read, as for the other operations; the
toolkit's thread and assignable reads SHALL answer without names instead (`rp-discussion`,
`rp-workflow`).

#### Scenario: disable an account
- **WHEN** a service account is disabled through the port
- **THEN** the provider refuses its next token request

#### Scenario: display names in one call
- **GIVEN** a person whose display name is "Ada Lovelace" and whose login name is her email, a machine account named "importer", and an id the provider does not know
- **WHEN** the display names of the three ids are read through the port
- **THEN** the answer is "Ada Lovelace" and "importer" for the first two, the third is absent, and the port was called once
