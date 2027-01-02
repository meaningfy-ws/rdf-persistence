"""Print a token for the user named on the command line, signed with the service's key file."""

import sys

from rdf_persistence.testkit import TokenSigner, file_key

ROLES = {"ada": ["founder"]}

signer = TokenSigner(roles_claim="roles", key=file_key("bees-key.pem"))
print(signer.issue(sub=sys.argv[1], roles=ROLES.get(sys.argv[1], []), expires_in=3600))
