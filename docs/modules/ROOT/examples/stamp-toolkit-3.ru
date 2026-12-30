# Way back to the earlier version: set the toolkit's stamp from 4 to 3. Your own schema's stamp stays.
# Replace {BASE} by the service's base IRI, which ends in a slash, in all three places.
# Run it on the system database, the application database and each tenant database, with the
# service stopped. Running it again changes nothing.
DELETE { GRAPH <{BASE}toolkit/schema-stamps> {
  <https://meaningfy.ws/ns/rdf-persistence> <https://meaningfy.ws/ns/rdf-persistence#dataSchemaVersion> "4" } }
INSERT { GRAPH <{BASE}toolkit/schema-stamps> {
  <https://meaningfy.ws/ns/rdf-persistence> <https://meaningfy.ws/ns/rdf-persistence#dataSchemaVersion> "3" } }
WHERE { GRAPH <{BASE}toolkit/schema-stamps> {
  <https://meaningfy.ws/ns/rdf-persistence> <https://meaningfy.ws/ns/rdf-persistence#dataSchemaVersion> "4" } }
