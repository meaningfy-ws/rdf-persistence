// tag::imports[]
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode, useMemo } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes, useParams } from "react-router";

import type { paths } from "../api/paths";
import { RpLayerProvider } from "../domain/generated/rp_react";
import type { Renderers } from "../domain/generated/rp_react";
import { createRpClient } from "../domain/generated/rp_client";
import { Assignees } from "./Assignees";
import { Export } from "./Export";
import { Layout } from "./Layout";
import { ScanContent, ScanUpload } from "./ScanUpload";
import { filters } from "./filters";
import { DetailPage, EditPage, Home, ListPage, NewPage } from "./pages";
import type { AppConfig } from "./pages";
import { resources } from "./resources";
// end::imports[]

// tag::client[]
const token = () => sessionStorage.getItem("rp-token") ?? undefined;
const client = createRpClient<paths>({ baseUrl: location.origin, token });
const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
// end::client[]

// tag::config[]
// The bespoke pages the generic ones link to: below `/libraries/{t}/`, `{id}` the open member.
const app: AppConfig = {
  resources,
  filters,
  links: {
    app: [{ label: "Export", to: "export" }],
    list: { Scan: [{ label: "Upload a scan", to: "scans/upload" }] },
    detail: {
      Book: [{ label: "Assignees", to: "books/{id}/assignees" }],
      Scan: [{ label: "Content", to: "scans/{id}/content" }],
    },
  },
};
// end::config[]

// tag::provider[]
/** One library: the layer for its tenant, then the layout and the page. */
function Library() {
  const { t = "" } = useParams();
  const params = useMemo(() => ({ t }), [t]);
  const renderers = useMemo<Renderers>(() => ({}), []);
  return (
    <RpLayerProvider
      client={client}
      resources={resources}
      params={params}
      baseUrl={location.origin}
      token={token}
      events="/libraries/{t}/rp-events"
      renderers={renderers}
    >
      <Layout app={app} />
    </RpLayerProvider>
  );
}
// end::provider[]

// tag::routes[]
createRoot(document.getElementById("root") as HTMLElement).render(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <BrowserRouter basename="/app">
        <Routes>
          <Route path="libraries/:t" element={<Library />}>
            <Route index element={<Home />} />
            <Route path="scans/upload" element={<ScanUpload />} />
            <Route path="scans/:id/content" element={<ScanContent />} />
            <Route path="books/:id/assignees" element={<Assignees />} />
            <Route path="export" element={<Export />} />
            <Route path=":className" element={<ListPage app={app} />} />
            <Route path=":className/new" element={<NewPage app={app} />} />
            <Route path=":className/:id" element={<DetailPage app={app} />} />
            <Route path=":className/:id/edit" element={<EditPage app={app} />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
// end::routes[]
