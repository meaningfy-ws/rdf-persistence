// Compile-time checks of the typed client over the toy's served document (typed-ts-client D-7).
// Nothing here runs: `tsc` must accept the correct calls and must refuse each line marked
// `@ts-expect-error` (an unused directive is itself an error).
import {
  createRpClient,
  memberIdOf,
  orThrow,
  pages,
  versionOf,
} from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import type { components, paths } from "../paths.js";

type Book = components["schemas"]["Book"];
type BookSummary = components["schemas"]["BookSummary"];

// tag::client[]
const api = createRpClient<paths>({ baseUrl: "http://localhost", token: () => "token" });
// end::client[]
const path = { t: "library" };

/** The correct half: create, read, replace, then walk the books listing. */
export async function correctCalls(): Promise<Array<Book | BookSummary>> {
  // tag::create-read-replace[]
  const created = await api.POST("/libraries/{t}/books", {
    params: { path },
    body: { label: "A book" },
  });
  const id = memberIdOf(created.response);

  const read = await api.GET("/libraries/{t}/books/{aggregate_id}", {
    params: { path: { ...path, aggregate_id: id } },
  });
  const book = orThrow(read);
  await api.PUT("/libraries/{t}/books/{aggregate_id}", {
    params: {
      path: { ...path, aggregate_id: id },
      header: { "If-Match": versionOf(read.response) },
    },
    body: { label: book.label ?? "A book" },
  });
  // end::create-read-replace[]

  // TC-1.4-12: the yielded array is typed by the page's own `items` (DD-8)
  const all: Array<Book | BookSummary> = [];
  // tag::pages[]
  for await (const items of pages((cursor) =>
    api.GET("/libraries/{t}/books", {
      params: { path, query: { cursor, fields: ["label"] } },
    }),
  )) {
    const typed: Book[] | BookSummary[] = items;
    all.push(...typed);
  }
  // end::pages[]
  return all;
}

/** The refused half: each directive names the case it proves. */
export async function refusedCalls(): Promise<void> {
  // TC-1.4-2: a path the service does not serve
  // @ts-expect-error
  await api.GET("/libraries/{t}/bookz", { params: { path } });

  // the worked example: a replace without its required If-Match header
  await api.PUT("/libraries/{t}/books/{aggregate_id}", {
    // @ts-expect-error
    params: { path: { ...path, aggregate_id: "b1" } },
    body: { label: "A book" },
  });

  // the worked example: a create body whose `label` is a number
  await api.POST("/libraries/{t}/books", {
    params: { path },
    // @ts-expect-error
    body: { label: 3 },
  });

  // TC-1.4-13: a listing whose page has no `items` (CollectionPage) is not a cursor-paged listing
  for await (const items of pages((_cursor) =>
    // @ts-expect-error
    api.GET("/libraries/{t}/books/{aggregate_id}/collections", {
      params: { path: { ...path, aggregate_id: "b1" } },
    }),
  )) {
    void items;
  }

  // TC-1.4-11: an offset-paged page (`items` and `next_offset`, as a search page) is refused (DD-2)
  type OffsetPage = { items: BookSummary[]; next_offset?: number };
  const offsetPaged = async (
    _cursor: string | undefined,
  ): Promise<{ data?: OffsetPage; error?: unknown; response: Response }> => ({
    data: { items: [], next_offset: 20 },
    response: new Response(),
  });
  // @ts-expect-error
  for await (const items of pages(offsetPaged)) {
    void items;
  }
}
