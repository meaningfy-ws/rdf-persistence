import { useEffect, useState } from "react";

import { api } from "./api.js";
import { orThrow, pages } from "./generated/rp_client.js";

const library: string = import.meta.env.VITE_RP_LIBRARY;

// tag::list[]
async function listLabels(): Promise<string[]> {
  const labels: string[] = [];
  for await (const items of pages((cursor) =>
    api.GET("/libraries/{t}/books", {
      params: { path: { t: library }, query: { cursor } },
    }),
  )) {
    for (const item of items) {
      labels.push(item.label ?? "");
    }
  }
  return labels;
}
// end::list[]

// tag::create[]
async function addBook(label: string): Promise<void> {
  const created = await api.POST("/libraries/{t}/books", {
    params: { path: { t: library } },
    body: { label },
  });
  orThrow(created);
}
// end::create[]

export function Books() {
  const [labels, setLabels] = useState<string[]>([]);
  const [label, setLabel] = useState("");

  const refresh = () => listLabels().then(setLabels);
  useEffect(() => {
    void refresh();
  }, []);

  return (
    <main>
      <ul>
        {labels.map((l, i) => (
          <li key={i}>{l}</li>
        ))}
      </ul>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          await addBook(label);
          setLabel("");
          await refresh();
        }}
      >
        <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Title" />
        <button type="submit">Add</button>
      </form>
    </main>
  );
}
