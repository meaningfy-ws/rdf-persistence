"""Print a token for the user named on the command line, signed with the service's key file."""

import sys

from rdf_persistence.testkit import TokenSigner, file_key

signer = TokenSigner(roles_claim="roles", key=file_key("first-api-key.pem"))
print(signer.issue(sub=sys.argv[1], roles=["founder"], expires_in=3600))
