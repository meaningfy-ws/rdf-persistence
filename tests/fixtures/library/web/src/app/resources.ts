// tag::resources[]
import type { paths } from "../api/paths";
import { defineResources } from "../domain/generated/rp_react";

// The served root classes the app shows: one entry each, the paths checked against the served document.
export const resources = defineResources<paths>({
  Author: {
    collection: "/libraries/{t}/authors",
    member: "/libraries/{t}/authors/{aggregate_id}",
    comments: "/libraries/{t}/authors/{aggregate_id}/comments",
  },
  Book: {
    collection: "/libraries/{t}/books",
    member: "/libraries/{t}/books/{aggregate_id}",
    comments: "/libraries/{t}/books/{aggregate_id}/comments",
    transitions: "/libraries/{t}/books/{aggregate_id}/transitions",
  },
  Scan: {
    collection: "/libraries/{t}/scans",
    member: "/libraries/{t}/scans/{aggregate_id}",
    comments: "/libraries/{t}/scans/{aggregate_id}/comments",
  },
  Shelf: {
    collection: "/libraries/{t}/shelves",
    member: "/libraries/{t}/shelves/{aggregate_id}",
    comments: "/libraries/{t}/shelves/{aggregate_id}/comments",
  },
});
// end::resources[]
