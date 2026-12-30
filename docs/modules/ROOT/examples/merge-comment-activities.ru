# Way back to the earlier version: put the comment activity graph back into the provenance graph.
# Replace {PROVENANCE_GRAPH} by the tenant's provenance graph IRI, in all three places.
# Run it on each tenant database, and on the application database if there is one, with that
# database's provenance graph, with the service stopped. Running it again changes nothing.
INSERT { GRAPH <{PROVENANCE_GRAPH}> { ?s ?p ?o } }
WHERE { GRAPH <{PROVENANCE_GRAPH}/comments> { ?s ?p ?o } } ;
DROP SILENT GRAPH <{PROVENANCE_GRAPH}/comments>
