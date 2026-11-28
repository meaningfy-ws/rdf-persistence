"""Language strings: an rdflib ``Literal`` with a well-formed language tag (langstring-support PD-10).

rdflib accepts a tag such as ``"en\\n"`` or ``"x"``, so the tag is checked here, with the one
pattern ``sparql.term()`` also uses.
"""

import re

LANGUAGE_TAG = re.compile(r"[A-Za-z]+(-[A-Za-z0-9]+)*")
