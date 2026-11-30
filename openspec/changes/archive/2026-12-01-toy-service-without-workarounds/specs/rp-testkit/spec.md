## ADDED Requirements

### Requirement: A test signer's key can be kept in a file

The testkit SHALL export `file_key(path, algorithm=RS256)`, which answers the unencrypted PKCS#8
PEM private key stored at `path`, and, when no file is there, creates one with a fresh key that
fits `algorithm` (as `new_key` makes it), readable by its owner only, and answers that key. A file
SHALL be written at most once and never rewritten: two callers that race to create it SHALL both
answer the key that was stored. A file that holds no unencrypted PEM private key, or a key that
does not fit `algorithm`, SHALL be refused with `ValueError` naming the path, and left unchanged.
`TokenSigner(key=file_key(path))` in two processes SHALL sign tokens that each other's JWKS
verifies. The function is for tests and toy servers; the library SHALL NOT import it.

#### Scenario: a server and a client in two processes
- **GIVEN** no file at `toy-key.pem`
- **WHEN** one process builds `TokenSigner(key=file_key("toy-key.pem"))` and serves its JWKS, and another process builds a signer the same way and issues a token
- **THEN** the first process's verifier accepts the token

#### Scenario: a restart keeps the key
- **GIVEN** a token issued by a signer from `toy-key.pem`
- **WHEN** the server process restarts and builds its signer from the same file
- **THEN** its verifier accepts the token until it expires

#### Scenario: the file is written once
- **GIVEN** eight callers asking `file_key` for the same absent file at once
- **THEN** each answers the same key and the file holds it

#### Scenario: a file that holds no key
- **GIVEN** a file at the path that holds no PEM private key
- **WHEN** `file_key` is called on it
- **THEN** it raises `ValueError` naming the path, and the file is unchanged
