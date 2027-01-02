# Way back to the earlier version: set the toolkit's stamp from 5 to 4. Your own schema's stamp stays.
# Replace {BASE} by the service's base IRI, which ends in a slash, in all three places.
# Run it on the system database, the application database and each tenant database, with the
# service stopped. Running it again changes nothing.
DELETE { GRAPH <{BASE}toolkit/schema-stamps> {
  <https://meaningfy.ws/ns/rdf-persistence> <https://meaningfy.ws/ns/rdf-persistence#dataSchemaVersion> "5" } }
INSERT { GRAPH <{BASE}toolkit/schema-stamps> {
  <https://meaningfy.ws/ns/rdf-persistence> <https://meaningfy.ws/ns/rdf-persistence#dataSchemaVersion> "4" } }
WHERE { GRAPH <{BASE}toolkit/schema-stamps> {
  <https://meaningfy.ws/ns/rdf-persistence> <https://meaningfy.ws/ns/rdf-persistence#dataSchemaVersion> "5" } }
