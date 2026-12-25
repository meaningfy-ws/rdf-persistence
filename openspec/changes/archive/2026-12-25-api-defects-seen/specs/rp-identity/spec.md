## MODIFIED Requirements

### Requirement: The token verifier follows the provider's signing algorithm

The token verifier SHALL accept every asymmetric signing algorithm the deployment allows, by
default RS256, RS384, RS512, PS256, PS384, PS512, ES256, ES384, ES512 and EdDSA, and SHALL verify a
token only with a key bound to the token's algorithm. It SHALL refuse to be built when the allowed
algorithms are empty, name `none` or any HMAC (HS*) algorithm, or name an algorithm its verification
library does not implement. It SHALL tolerate a configurable clock skew, by default 30 seconds, on
the token's expiry and not-before times. It SHALL NOT use a key to verify when the key's `use` is
present and not `sig`, or its `key_ops` is present and lacks `verify`: such a key is as unknown as
one that is not published. An answer that holds no key set or cannot be read, a discovered key set
address that is no URL, or a key set with no key left to verify with, leaves the identity provider
unavailable.

#### Scenario: the provider rotates to another asymmetric key type
- **GIVEN** a deployment with the default allowed algorithms
- **WHEN** a request carries a valid token signed with ES384
- **THEN** the request is accepted

#### Scenario: a key published without its algorithm
- **GIVEN** the provider publishes an RSA key that names no algorithm
- **WHEN** a request carries a valid token signed with that key and PS256
- **THEN** the request is accepted

#### Scenario: a token whose algorithm is not its key's
- **GIVEN** the provider publishes an RSA key that names RS256
- **WHEN** a request carries a token with that key's id and the algorithm PS256
- **THEN** the answer is 401 and no handler runs

#### Scenario: a token whose key is published for encryption
- **GIVEN** the provider publishes an RSA key with `use` set to `enc`, beside a signing key
- **WHEN** a request carries a token with the encryption key's id
- **THEN** the answer is 401 and no handler runs

#### Scenario: a key set whose only key is for encryption
- **GIVEN** the provider publishes a key set whose only key has `use` set to `enc`
- **WHEN** a request carries a token with that key's id
- **THEN** the identity provider is unavailable and no handler runs

#### Scenario: an answer without a key set
- **GIVEN** the provider answers the request for its key set with a JSON object that has no `keys`
- **WHEN** a request carries a token
- **THEN** the identity provider is unavailable and no handler runs

#### Scenario: a key set nested too deeply, or at an address that is no URL
- **GIVEN** a provider whose key set is 100000 nested arrays, or whose discovery document gives `https://idp.test:abc/keys` as the key set's address
- **WHEN** a request carries a token
- **THEN** the identity provider is unavailable and no handler runs

#### Scenario: a shared-secret algorithm in the configuration
- **GIVEN** a deployment that lists HS512 among its allowed algorithms
- **WHEN** the service is built
- **THEN** building fails, naming HS512

#### Scenario: an algorithm the library does not implement yet
- **GIVEN** a deployment that lists ML-DSA-65, which the verification library does not implement
- **WHEN** the service is built
- **THEN** building fails, naming ML-DSA-65; once a toolkit release pins a library version that implements it, the same configuration builds

#### Scenario: a small clock skew
- **GIVEN** the default clock skew
- **WHEN** a request carries a token that expired 10 seconds ago by the service's clock
- **THEN** the request is accepted, and a token that expired a minute ago is refused with 401
