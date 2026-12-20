"""The paging of a listing, for the route modules, which import no ``persistence.services`` module (split-the-api-kit DD-20)."""

from rdf_persistence.persistence.services.generated.rp_persistence_services import ListRequest
from rdf_persistence.persistence.services.list_request import page_request

__all__ = ["ListRequest", "page_request"]
