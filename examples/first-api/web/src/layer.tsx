import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { createRoot } from "react-dom/client";

import type { paths } from "./api/paths.js";
import { api } from "./api.js";
import { ResourceForm, ResourceList, RpLayerProvider, defineResources } from "./generated/rp_react/index.js";
import type { ListState } from "./generated/rp_react/index.js";

// tag::setup[]
const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
const resources = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});
const token = () => import.meta.env.VITE_RP_TOKEN;
// end::setup[]

// tag::page[]
function Books() {
  const [state, setState] = useState<ListState>({ filters: {}, cursors: [] });
  const [added, setAdded] = useState(0);
  return (
    <main>
      <h1>Books</h1>
      <ResourceList className="Book" state={state} onState={setState} onOpen={() => {}} />
      <h2>New book</h2>
      <ResourceForm key={added} className="Book" onCreated={() => setAdded(added + 1)} />
    </main>
  );
}
// end::page[]

// tag::mount[]
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={queries}>
    <RpLayerProvider
      client={api}
      resources={resources}
      params={{ t: import.meta.env.VITE_RP_LIBRARY }}
      baseUrl={`${location.origin}/api`}
      token={token}
    >
      <Books />
    </RpLayerProvider>
  </QueryClientProvider>,
);
// end::mount[]
