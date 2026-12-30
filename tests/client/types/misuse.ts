// Compile-time checks of the typed client over the toy's served document (typed-ts-client D-7).
// Nothing here runs: `tsc` must accept the correct calls and must refuse each line marked
// `@ts-expect-error` (an unused directive is itself an error).
import {
  ApiError,
  bytesBody,
  createRpClient,
  memberIdOf,
  offsetPages,
  orThrow,
  pages,
  upload,
  versionOf,
} from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import type { paths } from "../paths.js";
import type { components } from "../paths.js";

type Book = components["schemas"]["Book"];
type BookSummary = components["schemas"]["BookSummary"];
type TenantSummary = components["schemas"]["TenantSummary"];
type Referrer = components["schemas"]["Referrer"];
/** `true` when the two types are the same one, `any` and `unknown` told apart. */
type Same<A, B> = (<T>() => T extends A ? 1 : 2) extends <T>() => T extends B ? 1 : 2 ? true : false;

// tag::client[]
const api = createRpClient<paths>({ baseUrl: "http://localhost", token: () => "token" });
// end::client[]
const path = { t: "library" };

// tag::create-tenant[]
/** Creates a tenant and gives its id, the `t` of every other path. */
export async function createTenant(): Promise<string> {
  const made = await api.POST("/libraries", {
    body: { label: "Ghent", root: { description: "Books for all.", city: "Ghent" } },
  });
  orThrow(made);
  return memberIdOf(made.response);
}
// end::create-tenant[]

// tag::create-read-replace[]
/** Creates a book in the tenant `t`, reads it back and replaces its label. */
export async function createReadReplace(t: string): Promise<string> {
  const created = await api.POST("/libraries/{t}/books", {
    params: { path: { t } },
    body: { label: "A book" },
  });
  orThrow(created);
  const id = memberIdOf(created.response);

  const read = await api.GET("/libraries/{t}/books/{aggregate_id}", {
    params: { path: { t, aggregate_id: id } },
  });
  const book = orThrow(read);
  const replaced = await api.PUT("/libraries/{t}/books/{aggregate_id}", {
    params: {
      path: { t, aggregate_id: id },
      header: { "If-Match": versionOf(read.response) },
    },
    body: { label: `${book.label} (edited)` },
  });
  orThrow(replaced);
  return id;
}
// end::create-read-replace[]

// tag::refusal[]
/** Replaces a book's label with the version read earlier; says why when the service refuses. */
export async function replaceIfCurrent(t: string, id: string, version: string): Promise<string> {
  try {
    orThrow(
      await api.PUT("/libraries/{t}/books/{aggregate_id}", {
        params: { path: { t, aggregate_id: id }, header: { "If-Match": version } },
        body: { label: "New label" },
      }),
    );
    return "replaced";
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      // someone else replaced the book since `version` was read: read it again and retry
      return error.problem?.title ?? `HTTP ${error.status}`;
    }
    throw error;
  }
}
// end::refusal[]

// tag::pages[]
/** The labels of every book of the tenant `t`, read page by page. */
export async function bookLabels(t: string): Promise<string[]> {
  const labels: string[] = [];
  for await (const items of pages((cursor) =>
    api.GET("/libraries/{t}/books", {
      params: { path: { t }, query: { cursor } },
    }),
  )) {
    for (const item of items) {
      labels.push(item.label ?? "");
    }
  }
  return labels;
}
// end::pages[]

// tag::offset-pages[]
/** The labels of every tenant the caller may read, read page by page. */
export async function tenantLabels(): Promise<string[]> {
  const labels: string[] = [];
  for await (const tenants of offsetPages((offset) =>
    api.GET("/libraries", { params: { query: { offset } } }),
  )) {
    labels.push(...tenants.map((tenant) => tenant.label));
  }
  return labels;
}

/** The IRIs of what refers to the book `aggregate_id` of the tenant `t`, read page by page. */
export async function bookReferrers(t: string, aggregate_id: string): Promise<string[]> {
  const iris: string[] = [];
  for await (const referrers of offsetPages((offset) =>
    api.GET("/libraries/{t}/books/{aggregate_id}/referrers", {
      params: { path: { t, aggregate_id }, query: { offset } },
    }),
  )) {
    iris.push(...referrers.map((item) => item.referrer));
  }
  return iris;
}
// end::offset-pages[]

// tag::upload[]
/** Uploads a scan of the book `bookIri` (the `id` of a book read), replaces its file, reads it back. */
export async function scanBook(t: string, bookIri: string, pdf: Blob, newPdf: Blob): Promise<Blob> {
  const document = { label: "A scan", scan_of: bookIri };
  const created = await api.POST("/libraries/{t}/scans", {
    params: { path: { t } },
    ...upload(pdf, "scan.pdf", document),
  });
  orThrow(created);
  const id = memberIdOf(created.response);

  const replaced = await api.PUT("/libraries/{t}/scans/{aggregate_id}/content", {
    params: {
      path: { t, aggregate_id: id },
      header: { "If-Match": versionOf(created.response) },
    },
    ...upload(newPdf, "scan.pdf", document),
  });
  orThrow(replaced);

  const content = await api.GET("/libraries/{t}/scans/{aggregate_id}/content", {
    params: { path: { t, aggregate_id: id } },
    parseAs: "blob",
  });
  return orThrow(content);
}
// end::upload[]

// tag::dump-restore[]
/** Dumps the tenant `t` as a gzipped archive and restores it as a new tenant; gives its id. */
export async function copyTenant(t: string): Promise<string> {
  const dump = orThrow(
    await api.GET("/libraries/{t}/dump", { params: { path: { t } }, parseAs: "blob" }),
  );
  const restored = await api.POST("/libraries/restore", { ...bytesBody(dump) });
  orThrow(restored);
  return memberIdOf(restored.response);
}
// end::dump-restore[]

/** TC-1.3c: a stream needs its media type and its length. */
export function streamWithoutItsLength(stream: ReadableStream<Uint8Array>): void {
  bytesBody(stream, "application/gzip", 3); // compiles
  // @ts-expect-error a stream without its media type and length
  bytesBody(stream);
  // @ts-expect-error a stream without its length
  bytesBody(stream, "application/gzip");
}

/** TC-1.4-12, #988: the yielded array is typed by the request, whole items or summaries. */
export async function typedItems(): Promise<Array<Book | BookSummary>> {
  const all: Array<Book | BookSummary> = [];
  for await (const items of pages((cursor) =>
    api.GET("/libraries/{t}/books", { params: { path, query: { cursor } } }),
  )) {
    const books: Book[] = items;
    all.push(...books);
  }
  // tag::fields[]
  for await (const items of pages(
    (cursor, fields) => api.GET("/libraries/{t}/books", { params: { path, query: { cursor, fields } } }),
    ["label"],
  )) {
    const summaries: BookSummary[] = items;
    all.push(...summaries);
  }
  // end::fields[]
  return all;
}

/** #1059: a filter through a reference, `scan_of` pointing at a book, is a declared query parameter. */
export async function pathFilters(): Promise<void> {
  await api.GET("/libraries/{t}/scans", {
    params: { path, query: { "scan_of.label": ["A book"], "scan_of.label~": "book" } },
  });
}

/** The refused half: each directive names the case it proves. */
export async function refusedCalls(): Promise<void> {
  // #1059: a path the route does not accept is not a declared query parameter
  await api.GET("/libraries/{t}/scans", {
    // @ts-expect-error
    params: { path, query: { "scan_of.nowhere": ["x"] } },
  });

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

  // #988: a walk without `fields` yields whole items, never summaries
  for await (const items of pages((cursor) =>
    api.GET("/libraries/{t}/books", { params: { path, query: { cursor } } }),
  )) {
    // @ts-expect-error
    const summaries: BookSummary[] = items;
    void summaries;
  }

  // #988: a walk with `fields` yields summaries, never whole items
  for await (const items of pages(
    (cursor, fields) => api.GET("/libraries/{t}/books", { params: { path, query: { cursor, fields } } }),
    ["label"],
  )) {
    // @ts-expect-error
    const books: Book[] = items;
    void books;
  }

  // #989: a member page pages by offset and carries no `next_cursor`, so `pages` refuses it
  // @ts-expect-error
  for await (const items of pages((_cursor) =>
    api.GET("/libraries/{t}/shelves/{aggregate_id}/members", {
      params: { path: { ...path, aggregate_id: "s1" } },
    }),
  )) {
    void items;
  }

  // #989: `offsetPages` refuses a cursor-paged listing
  for await (const items of offsetPages((_offset) =>
    // @ts-expect-error
    api.GET("/libraries/{t}/books", { params: { path } }),
  )) {
    void items;
  }

  // #1281: the walk yields the arrays of the document's own types; a member page's is as it was
  type Answer<P> = Promise<{ data?: P; error?: unknown; response: Response }>;
  type Position = { offset: number; limit: number; total: number };
  const tenantWalk = offsetPages((offset) => api.GET("/libraries", { params: { query: { offset } } }));
  const tenantItems: Same<typeof tenantWalk, AsyncGenerator<TenantSummary[]>> = true;
  const referrerWalk = offsetPages((offset) =>
    api.GET("/libraries/{t}/books/{aggregate_id}/referrers", {
      params: { path: { ...path, aggregate_id: "b1" }, query: { offset } },
    }),
  );
  const referrerItems: Same<typeof referrerWalk, AsyncGenerator<Referrer[]>> = true;
  const memberWalk = offsetPages(null as unknown as (offset: number) => Answer<Position & { items: Book[] }>);
  const memberItems: Same<typeof memberWalk, AsyncGenerator<Book[]>> = true;
  void [tenantItems, referrerItems, memberItems];

  // #1281: a page with a cursor stays refused, unless its items are tenant summaries
  type CursorPageOf<I> = Position & { items?: I[]; next_cursor?: string };
  type CursorCallOf<I> = (offset: number) => Answer<CursorPageOf<I>>;
  // @ts-expect-error whole items
  offsetPages(null as unknown as CursorCallOf<Book>);
  // @ts-expect-error summaries
  offsetPages(null as unknown as CursorCallOf<BookSummary>);
  // @ts-expect-error items of no known type
  offsetPages(null as unknown as CursorCallOf<unknown>);
  // @ts-expect-error untyped items
  offsetPages(null as unknown as CursorCallOf<any>);
  // @ts-expect-error an aggregate that has the slots of a tenant summary, and one more
  offsetPages(null as unknown as CursorCallOf<TenantSummary & { genre?: string }>);
  type TenantLike = TenantSummary & { genre: string };
  // @ts-expect-error tenant summaries, some with one more key
  offsetPages(null as unknown as CursorCallOf<TenantSummary | TenantLike>);
  // @ts-expect-error a page of tenant summaries or a page of those with one more key
  offsetPages(null as unknown as (offset: number) => Answer<CursorPageOf<TenantSummary> | CursorPageOf<TenantLike>>);
  // @ts-expect-error tenant summaries among other items
  offsetPages(null as unknown as CursorCallOf<TenantSummary | Book>);
  // @ts-expect-error a page of tenant summaries or a page of others
  offsetPages(null as unknown as (offset: number) => ReturnType<CursorCallOf<TenantSummary>> | ReturnType<CursorCallOf<Book>>);
  // @ts-expect-error a page whose array has another name
  offsetPages(null as unknown as (offset: number) => Answer<components["schemas"]["CollectionPage"]>);
  // @ts-expect-error an untyped page
  offsetPages(null as unknown as (offset: number) => Answer<any>);
  type CursorReferrers = Position & { referrers: Referrer[]; next_cursor?: string };
  // @ts-expect-error referrers with a cursor
  offsetPages(null as unknown as (offset: number) => Answer<CursorReferrers>);
  type EitherPage = (Position & { referrers: Referrer[] }) | (Position & { items: Book[]; next_cursor?: string });
  // @ts-expect-error a page of referrers or a page with a cursor
  offsetPages(null as unknown as (offset: number) => Answer<EitherPage>);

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
