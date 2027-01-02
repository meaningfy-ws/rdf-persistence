"""The query text of the outbox: the templates ``Outbox`` fills and sends.

A record's statements are divided across the provenance graph and the comment activity graph, so each
group of patterns that one graph holds together has a graph variable of its own, bound to either
(comment-activity-graph D-5).
"""

# Every activity typed $type that has the statement ($predicate $object): its own
# statements and those of its generations and invalidations, one row per triple and activity (PD-11).
# The selective statement ($predicate $object) comes first, then the type, so the store starts from the
# few activities that hold the statement; the parts are read through $generation and $invalidation.
# $of_entity is empty, or requires a generation of one entity (D-6 b).
READ_ACTIVITIES = """
SELECT DISTINCT ?activity ?s ?p ?o WHERE {
  VALUES ?g1 { $provenance $comments } GRAPH ?g1 { ?activity $predicate $object }
  VALUES ?g2 { $provenance $comments } GRAPH ?g2 { ?activity a $type }
  $of_entity
  { VALUES ?g3 { $provenance $comments } GRAPH ?g3 { ?activity ?p ?o } BIND (?activity AS ?s) }
  UNION { VALUES ?g4 { $provenance $comments } VALUES ?link { $generation $invalidation }
          GRAPH ?g4 { ?activity ?link ?s . ?s ?p ?o } }
  FILTER (?p NOT IN ($plumbing))
}
"""
# The $of_entity of READ_ACTIVITIES that requires a generation of $entity.
OF_ENTITY = (
    "VALUES ?g5 { $provenance $comments } "
    "GRAPH ?g5 { ?activity $generation ?of_part . ?of_part $p_entity $entity }"
)
# One page of the activities that generated or invalidated a version of $entity, oldest start first (an
# unbound start sorts first), ties by IRI: the inner query pages, the outer takes each selected activity's
# own statements and its parts', as READ_ACTIVITIES does. The outer result is unordered (model-extension D-6).
READ_HISTORY = """
SELECT DISTINCT ?activity ?s ?p ?o WHERE {
  { SELECT DISTINCT ?activity ?start WHERE {
      VALUES ?g1 { $provenance $comments }
      GRAPH ?g1 { ?activity ($generation|$invalidation) ?of_part . ?of_part $p_entity $entity }
      OPTIONAL { VALUES ?g2 { $provenance $comments } GRAPH ?g2 { ?activity $started ?start } }
    } ORDER BY ?start ?activity LIMIT $limit OFFSET $offset }
  { VALUES ?g3 { $provenance $comments } GRAPH ?g3 { ?activity ?p ?o } BIND (?activity AS ?s) }
  UNION { VALUES ?g4 { $provenance $comments } VALUES ?link { $generation $invalidation }
          GRAPH ?g4 { ?activity ?link ?s . ?s ?p ?o } }
  FILTER (?p NOT IN ($plumbing))
}
"""
# The types of every registered aggregate among $members, one row with no type for one that has none.
READ_TYPES = """
SELECT ?m ?type WHERE {
  VALUES ?m { $members }
  GRAPH $registry { ?g $p_kind $aggregate ; $p_owned_by ?m }
  OPTIONAL { GRAPH ?g { ?m a ?type } }
}
"""
# Each class, or none, that the records name for each of $members, and when one last started: one row
# per class however many records there are.
READ_LAST_CLASSES = """
SELECT ?m ?class (MAX(COALESCE(?start, $never)) AS ?last) WHERE {
  VALUES ?m { $members }
  VALUES ?g1 { $provenance $comments }
  GRAPH ?g1 { ?part $p_entity ?m . ?activity ($generation|$invalidation) ?part
              OPTIONAL { ?part $p_class ?class } }
  OPTIONAL { VALUES ?g2 { $provenance $comments } GRAPH ?g2 { ?activity $started ?start } }
} GROUP BY ?m ?class
"""
# Every activity with a pending mark, of any type: its own statements, its parts' and the mark's value.
READ_PENDING = """
SELECT DISTINCT ?activity ?since ?s ?p ?o WHERE {
  VALUES ?g1 { $provenance $comments } GRAPH ?g1 { ?activity $pending_since ?since }
  { VALUES ?g2 { $provenance $comments } GRAPH ?g2 { ?activity ?p ?o } BIND (?activity AS ?s) }
  UNION { VALUES ?g3 { $provenance $comments } VALUES ?link { $generation $invalidation }
          GRAPH ?g3 { ?activity ?link ?s . ?s ?p ?o } }
  FILTER (?p NOT IN ($plumbing))
}
"""
# When the activity $id was relayed.
READ_RELAYED_AT = "SELECT ?at WHERE { VALUES ?home { $provenance $comments } GRAPH ?home { $id $relayed_at ?at } }"
# Every activity relayed at or after $since (a mark that is no timestamp does not compare, so it drops
# out), except $id: its own statements, its parts' and the mark's value, as READ_PENDING (PD-12).
READ_RELAYED = """
SELECT DISTINCT ?activity ?at ?s ?p ?o WHERE {
  VALUES ?g1 { $provenance $comments } GRAPH ?g1 { ?activity $relayed_at ?at }
  FILTER (?at >= $since && ?activity != $id)
  { VALUES ?g2 { $provenance $comments } GRAPH ?g2 { ?activity ?p ?o } BIND (?activity AS ?s) }
  UNION { VALUES ?g3 { $provenance $comments } VALUES ?link { $generation $invalidation }
          GRAPH ?g3 { ?activity ?link ?s . ?s ?p ?o } }
  FILTER (?p NOT IN ($plumbing))
}
"""
# Add $mark to the pending activity $id at the store's clock, in the graph that holds it; a $mark it has
# is kept, and nothing happens when it is not pending.
MARK_OFFERED = (
    "INSERT { GRAPH ?home { $id $mark ?at } } "
    "WHERE { VALUES ?home { $provenance $comments } GRAPH ?home { $id $pending_since ?since } "
    "OPTIONAL { GRAPH ?home { $id $mark ?was } } BIND (COALESCE(?was, NOW()) AS ?at) }"
)
# The same, and the pending mark is removed.
MARK_ACTIVITY = (
    "DELETE { GRAPH ?home { $id $pending_since ?since } } "
    "INSERT { GRAPH ?home { $id $mark ?at } } "
    "WHERE { VALUES ?home { $provenance $comments } GRAPH ?home { $id $pending_since ?since } "
    "OPTIONAL { GRAPH ?home { $id $mark ?was } } BIND (COALESCE(?was, NOW()) AS ?at) }"
)
# The activities that are still pending and have the mark $mark.
READ_OFFERED = (
    "SELECT ?activity WHERE { VALUES ?home { $provenance $comments } "
    "GRAPH ?home { ?activity $pending_since ?since ; $mark ?at } }"
)
