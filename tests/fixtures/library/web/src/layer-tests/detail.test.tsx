import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { ResourceDetail } from "../domain/generated/rp_react/detail";
import type { Renderers } from "../domain/generated/rp_react/fields";
import { RpLayerProvider, defineResources } from "../domain/generated/rp_react/index";

// The toy's served shapes and context, the documents the service serves at /shapes.ttl and /context.jsonld.
const GENERATED = resolve(dirname(fileURLToPath(import.meta.url)), "../../../domain/generated");
const SHAPES = readFileSync(resolve(GENERATED, "shapes.ttl"), "utf-8");
const CONTEXT = readFileSync(resolve(GENERATED, "context.jsonld"), "utf-8");

const BASE = "http://svc.test";
const LIB = "https://example.org/ns/library#";
const XSD_STRING = "http://www.w3.org/2001/XMLSchema#string";
const SHUI = "http://www.w3.org/ns/shacl-ui/";
const BOTH = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
  Author: { collection: "/libraries/{t}/authors", member: "/libraries/{t}/authors/{aggregate_id}" },
});
const BOOKS_ONLY = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});

/** The toy's model with two groups, Details then Admin, and a property of each; Edition names the `label` viewer. */
function grouped(viewer = "LabelViewer") {
  const property = (term: string, title: string, group: string, extra = "") =>
    `[ sh:path <${LIB}${term}> ; sh:name "${title}" ; sh:order 1 ; sh:datatype <${XSD_STRING}> ; sh:maxCount 1 ; sh:group lib:${group} ; ${extra} ]`;
  const shapes = [
    SHAPES,
    `lib:Admin rdfs:label "Admin" ; sh:order 2 .`,
    `lib:Details rdfs:label "Details" ; sh:order 1 .`,
    `lib:Book sh:property ${property("shelfmark", "Shelfmark", "Admin")} , ${property("edition", "Edition", "Details", `<${SHUI}viewer> <${SHUI}${viewer}>`)} .`,
  ].join("\n");
  const context = JSON.parse(CONTEXT) as { "@context": Record<string, unknown> };
  for (const term of ["shelfmark", "edition"]) context["@context"][term] = { "@id": `${LIB}${term}` };
  return { shapes, context: JSON.stringify(context) };
}

const problem = (status: number, type: string, title: string, more: Record<string, unknown> = {}) =>
  Response.json({ type, title, status, ...more }, { status, headers: { "Content-Type": "application/problem+json" } });

const BOOK = {
  isbn: "111",
  label: "Dune",
  edition: "Second",
  shelfmark: "S-9",
};
const BOOK_PATH = "/libraries/t1/books/b1";
const AUTHOR_PATH = "/libraries/t1/authors/a1";

/** The member as the service serves it, with its version and the caller's allowed actions. */
const read = (body: Record<string, unknown>, allowed = "read, modify, delete", version = '"v3"') => () =>
  Response.json(body, { headers: { ETag: version, "Allowed-Actions": allowed } });

interface Sent {
  method: string;
  path: string;
  ifMatch: string | null;
}
type Handler = (sent: Sent) => Response;

function fakeService(handlers: Record<string, Handler>, model = { shapes: SHAPES, context: CONTEXT }) {
  const seen: Sent[] = [];
  const files: Record<string, string> = { "/shapes.ttl": model.shapes, "/context.jsonld": model.context };
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    const path = new URL(request.url).pathname;
    if (path === "/workflows.json") return Response.json({ followed_by: [] });
    if (files[path] !== undefined) return new Response(files[path]);
    const sent: Sent = { method: request.method, path, ifMatch: request.headers.get("If-Match") };
    seen.push(sent);
    const handler = handlers[`${request.method} ${path}`];
    return handler ? handler(sent) : new Response("not found", { status: 404 });
  });
  const of = (method: string) => seen.filter((s) => s.method === method);
  return { fetchFn, of };
}

interface Options {
  className?: string;
  id?: string;
  model?: { shapes: string; context: string };
  renderers?: Renderers;
  resources?: ReturnType<typeof defineResources>;
}

function mount(handlers: Record<string, Handler>, options: Options = {}) {
  const { className = "Book", id = "b1" } = options;
  const service = fakeService(handlers, options.model);
  vi.stubGlobal("fetch", service.fetchFn);
  const onOpen = vi.fn();
  const onEdit = vi.fn();
  const onDeleted = vi.fn();
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: service.fetchFn });
  const tree = () => (
    <QueryClientProvider client={queries}>
      <RpLayerProvider
        client={client}
        resources={options.resources ?? BOTH}
        params={{ t: "t1" }}
        baseUrl={BASE}
        token={() => "tok"}
        renderers={options.renderers}
      >
        <ResourceDetail className={className} id={id} onOpen={onOpen} onEdit={onEdit} onDeleted={onDeleted} />
      </RpLayerProvider>
    </QueryClientProvider>
  );
  const { container, rerender } = render(tree());
  return { ...service, container, onOpen, onEdit, onDeleted, rerenderAgain: () => rerender(tree()) };
}

const confirm = async () => {
  await userEvent.click(await screen.findByRole("button", { name: "Delete" }));
  return screen.findByRole("dialog");
};

beforeEach(() => {
  vi.spyOn(console, "warn").mockImplementation(() => undefined); // the reader warns of the toy's unnamed properties
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the fields", () => {
  // TC-2.5-1
  it("shows the ungrouped fields first, then each group under its label, and leaves the empty ones out", async () => {
    const { container } = mount({ [`GET ${BOOK_PATH}`]: read(BOOK) }, { model: grouped() });
    await screen.findByText("Dune");
    const outline = [...container.querySelectorAll("h3, dt")].map((node) => `${node.tagName.toLowerCase()} ${node.textContent}`);
    expect(outline, "ungrouped first, then the groups in order").toEqual(["dt ISBN", "dt Label", "h3 Details", "dt Edition", "h3 Admin", "dt Shelfmark"]);
    expect(screen.queryByText("Genre"), "an empty field is absent").toBeNull();
  });

  // TC-2.5-5
  it("shows a value through the application's viewer renderer", async () => {
    mount(
      { [`GET ${BOOK_PATH}`]: read(BOOK) },
      { model: grouped(), renderers: { byViewer: { label: ({ value }) => <em data-testid="viewed">{String(value).toUpperCase()}</em> } } },
    );
    expect((await screen.findByTestId("viewed")).textContent).toBe("SECOND");
  });

  it("warns once of a viewer name the layer does not know and shows the value by its kind", async () => {
    const { rerenderAgain } = mount({ [`GET ${BOOK_PATH}`]: read(BOOK) }, { model: grouped("MysteryViewer") });
    expect((await screen.findByText("Second")).tagName, "the value by its kind").toBe("DD");
    const warnings = () => vi.mocked(console.warn).mock.calls.filter(([text]) => String(text).includes("viewer"));
    expect(warnings(), "one warning, naming the field and the viewer").toEqual([["edition: the viewer mystery is not one of the layer's; using the default"]]);
    rerenderAgain();
    expect((await screen.findByText("Second")).tagName, "the value still shows after a render").toBe("DD");
    expect(warnings(), "a later render does not warn again").toHaveLength(1);
  });

  // react-layer-follow-ups D-7
  it.each([
    ["a CURIE", "review:in_review"],
    ["a fragment IRI", "https://ex.org/wf/review#in_review"],
    ["a path IRI", "https://ex.org/wf/review/in_review"],
  ])("shows the workflow status as the state's name, served as %s", async (_form, served) => {
    mount({ [`GET ${BOOK_PATH}`]: read({ ...BOOK, workflow_status: served }) });
    const state = await screen.findByTestId("rp-field-workflow_status");
    expect(within(state).getByText("in_review").tagName, "the name alone").toBe("DD");
  });

  it("lets the application's viewer win over the state's name", async () => {
    const shapes = SHAPES.replaceAll('sh:name "Workflow status" ;', `sh:name "Workflow status" ; <${SHUI}viewer> <${SHUI}LabelViewer> ;`);
    mount(
      { [`GET ${BOOK_PATH}`]: read({ ...BOOK, workflow_status: "review:in_review" }) },
      { model: { shapes, context: CONTEXT }, renderers: { byViewer: { label: ({ value }) => <em data-testid="viewed">{String(value)}</em> } } },
    );
    expect((await screen.findByTestId("viewed")).textContent, "the viewer's output, whole").toBe("review:in_review");
  });

  // TC-2.5-6
  it("shows a language text with its language, and a part as its count and labels", async () => {
    const body = {
      titles: [{ "@value": "Dune", "@language": "en" }],
      chapters: [
        { "@id": "https://example.org/chapters/c1", label: "One" },
        { "@id": "https://example.org/chapters/c2", label: "Two" },
      ],
    };
    mount({ [`GET ${BOOK_PATH}`]: read(body) });
    expect((await screen.findByText("Dune (en)")).tagName).toBe("DD");
    expect(screen.getByText("2: One, Two").tagName, "the count, then the labels").toBe("DD");
  });

  it("shows a registered reference as a button that opens its target", async () => {
    const { onOpen } = mount({ [`GET ${BOOK_PATH}`]: read({ written_by: `${BASE}/libraries/t1/authors/a1` }) });
    await userEvent.click(await screen.findByRole("button", { name: "a1" }));
    expect(onOpen).toHaveBeenCalledExactlyOnceWith("Author", "a1");
  });

  // react-layer-follow-ups D-9
  it("labels a reference button with the target's label", async () => {
    mount({ [`GET ${BOOK_PATH}`]: read({ written_by: `${BASE}/libraries/t1/authors/a1` }), [`GET ${AUTHOR_PATH}`]: read({ label: "Tolkien" }) });
    expect(await screen.findByRole("button", { name: "Tolkien" })).toBeTruthy();
  });

  it("shows the id, with no alert, when the target's read is forbidden", async () => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read({ written_by: `${BASE}/libraries/t1/authors/a1` }),
      [`GET ${AUTHOR_PATH}`]: () => problem(403, "https://x.test/problems/forbidden", "Forbidden"),
    });
    await waitFor(() => expect(of("GET").some((s) => s.path === AUTHOR_PATH)).toBe(true));
    expect(await screen.findByRole("button", { name: "a1" })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows a reference to a class the application did not register as its IRI", async () => {
    const iri = `${BASE}/libraries/t1/authors/a1`;
    mount({ [`GET ${BOOK_PATH}`]: read({ written_by: iri }) }, { resources: BOOKS_ONLY });
    expect((await screen.findByText(iri)).closest("dd"), "text in a value").not.toBeNull();
    expect(screen.queryByRole("button", { name: "a1" })).toBeNull();
  });
});

describe("the actions", () => {
  // TC-2.5-2
  it("offers neither Edit nor Delete to a reader", async () => {
    mount({ [`GET ${BOOK_PATH}`]: read(BOOK, "read") });
    await screen.findByText("Dune");
    expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
  });

  it("calls onEdit from Edit", async () => {
    const { onEdit } = mount({ [`GET ${BOOK_PATH}`]: read(BOOK, "read, modify") });
    await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
    expect(onEdit).toHaveBeenCalledOnce();
    expect(screen.queryByRole("button", { name: "Delete" }), "no delete right").toBeNull();
  });
});

describe("the delete", () => {
  // TC-2.5-3
  it("asks, then deletes against the version read and calls onDeleted", async () => {
    const { of, onDeleted } = mount({
      [`GET ${BOOK_PATH}`]: read(BOOK),
      [`DELETE ${BOOK_PATH}`]: () => new Response(null, { status: 204 }),
    });
    const dialog = await confirm();
    expect(dialog.textContent, "names the book by its label").toContain("Delete Dune?");
    expect(of("DELETE"), "nothing sent before the confirmation").toHaveLength(0);
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(onDeleted).toHaveBeenCalledOnce());
    expect(of("DELETE").map((s) => s.ifMatch)).toEqual(['"v3"']);
  });

  it("names the member by its id when it has no label, and Cancel sends nothing", async () => {
    const { of } = mount({ [`GET ${BOOK_PATH}`]: read({ isbn: "111" }) });
    const dialog = await confirm();
    expect(dialog.textContent).toContain("Delete b1?");
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(of("DELETE")).toHaveLength(0);
  });

  // TC-2.5-4
  it("lists the referrers of a delete refused as in use, with the more and the hidden", async () => {
    const referrer = (id: string) => ({
      referrer: `${BASE}/libraries/t1/books/${id}`,
      referrer_class: "Book",
      referrer_slot: "written_by",
      referrer_rp_path: "/libraries/{t}/books",
      referrer_id: id,
    });
    const { onOpen } = mount(
      {
        [`GET ${AUTHOR_PATH}`]: read({}),
        [`DELETE ${AUTHOR_PATH}`]: () =>
          problem(409, "https://x.test/problems/in-use", "In use", { referrers: [referrer("b1"), referrer("b2")], more_count: 1, hidden_count: 2 }),
      },
      { className: "Author", id: "a1" },
    );
    const dialog = await confirm();
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirm" }));
    const first = await within(dialog).findByRole("button", { name: "Book b1" });
    expect(within(dialog).getByRole("button", { name: "Book b2" })).toBeTruthy();
    expect(within(dialog).getByText("and 1 more")).toBeTruthy();
    expect(within(dialog).getByText("2 you cannot see")).toBeTruthy();
    await userEvent.click(first);
    expect(onOpen).toHaveBeenCalledExactlyOnceWith("Book", "b1");
  });

  // DD-5: the service may not locate a referrer
  it("shows the label of a referrer that has one, and the IRI, with no button, of one without an id", async () => {
    const lost = "https://x.test/elsewhere/9";
    mount(
      {
        [`GET ${AUTHOR_PATH}`]: read({}),
        [`DELETE ${AUTHOR_PATH}`]: () =>
          problem(409, "https://x.test/problems/in-use", "In use", {
            referrers: [
              { referrer: `${BASE}/libraries/t1/books/b1`, referrer_class: "Book", referrer_slot: "written_by", referrer_id: "b1", referrer_label: "Dune" },
              { referrer: lost, referrer_class: "Book", referrer_slot: "written_by" },
            ],
            more_count: 0,
            hidden_count: 0,
          }),
      },
      { className: "Author", id: "a1" },
    );
    const dialog = await confirm();
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirm" }));
    await within(dialog).findByRole("button", { name: "Dune" });
    expect(within(dialog).getByText(lost), "the IRI as text").toBeTruthy();
    expect(within(dialog).getAllByRole("button").map((b) => b.textContent), "no button for it").toEqual(["Dune", "Confirm", "Cancel"]);
    expect(within(dialog).queryByText(/and \d+ more|cannot see/), "no counts of zero").toBeNull();
  });

  describe("the referrers' labels (D-8)", () => {
    const AUTHOR_REFERRERS = `${AUTHOR_PATH}/referrers`;
    const WITH_REFERRERS = defineResources<paths>({
      Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
      Author: {
        collection: "/libraries/{t}/authors",
        member: "/libraries/{t}/authors/{aggregate_id}",
        referrers: "/libraries/{t}/authors/{aggregate_id}/referrers",
      },
    });
    const entry = (id: string) => ({ referrer: `${BASE}/libraries/t1/books/${id}`, referrer_class: "Book", referrer_slot: "written_by", referrer_id: id });
    const inUse = () => problem(409, "https://x.test/problems/in-use", "In use", { referrers: [entry("b1"), entry("b2")], more_count: 0, hidden_count: 0 });
    const refuse = async (handlers: Record<string, Handler>, resources: ReturnType<typeof defineResources>) => {
      const service = mount({ [`GET ${AUTHOR_PATH}`]: read({}), [`DELETE ${AUTHOR_PATH}`]: inUse, ...handlers }, { className: "Author", id: "a1", resources });
      const dialog = await confirm();
      await userEvent.click(within(dialog).getByRole("button", { name: "Confirm" }));
      return { ...service, dialog };
    };

    it("names a referrer by the label the referrers read gives, matched on its IRI", async () => {
      const { dialog, fetchFn } = await refuse(
        {
          [`GET ${AUTHOR_REFERRERS}`]: () => Response.json({ referrers: [{ ...entry("b2"), referrer_label: "Emma" }, { ...entry("b1"), referrer_label: "Dune" }], hidden_count: 0 }),
        },
        WITH_REFERRERS,
      );
      await within(dialog).findByRole("button", { name: "Dune" });
      expect(within(dialog).getByRole("button", { name: "Emma" })).toBeTruthy();
      const asked = fetchFn.mock.calls.map(([input]) => new URL(String(input instanceof Request ? input.url : input))).find((u) => u.pathname === AUTHOR_REFERRERS);
      expect(asked?.search).toContain("with=label");
      expect(asked?.search).toContain("limit=2");
    });

    it("falls back to class and id, with no alert, when the referrers read is refused", async () => {
      const { dialog, of } = await refuse({ [`GET ${AUTHOR_REFERRERS}`]: () => problem(403, "https://x.test/problems/forbidden", "Forbidden") }, WITH_REFERRERS);
      await within(dialog).findByRole("button", { name: "Book b1" });
      await waitFor(() => expect(of("GET").some((s) => s.path === AUTHOR_REFERRERS)).toBe(true));
      expect(within(dialog).getByRole("button", { name: "Book b2" })).toBeTruthy();
      expect(screen.queryByText("Forbidden")).toBeNull();
    });

    it("makes no referrers read for a class with no referrers route", async () => {
      const { dialog, of } = await refuse({}, BOTH);
      await within(dialog).findByRole("button", { name: "Book b1" });
      expect(of("GET").some((s) => s.path.endsWith("/referrers"))).toBe(false);
    });
  });

  it.each([
    ["409 conflict", 409, "https://x.test/problems/conflict"],
    ["412", 412, "https://x.test/problems/precondition-failed"],
  ])("tells of a change since the page was opened on %s, and Reload reads the member again", async (_name, status, type) => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read(BOOK),
      [`DELETE ${BOOK_PATH}`]: () => problem(status, type, "Conflict"),
    });
    const dialog = await confirm();
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirm" }));
    expect((await within(dialog).findByRole("alert")).textContent).toBe("This was changed since you opened it. Reloading discards your edits.");
    const before = of("GET").length;
    await userEvent.click(within(dialog).getByRole("button", { name: "Reload" }));
    await waitFor(() => expect(of("GET").length).toBeGreaterThan(before));
    expect(screen.queryByRole("button", { name: "Reload" }), "the refusal is cleared").toBeNull();
  });

  it("tells a caller who may not delete", async () => {
    mount({
      [`GET ${BOOK_PATH}`]: read(BOOK),
      [`DELETE ${BOOK_PATH}`]: () => problem(403, "https://x.test/problems/forbidden", "Forbidden"),
    });
    const dialog = await confirm();
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirm" }));
    expect((await within(dialog).findByRole("alert")).textContent).toBe("You may not delete this.");
  });
});

describe("the download (D-10)", () => {
  const SCAN_PATH = "/libraries/t1/scans/s1";
  const SCAN_MEMBER = "/libraries/{t}/scans/{aggregate_id}";
  const WITH_CONTENT = defineResources<paths>({ Scan: { collection: "/libraries/{t}/scans", member: SCAN_MEMBER, content: `${SCAN_MEMBER}/content` } });
  const NO_CONTENT = defineResources<paths>({ Scan: { collection: "/libraries/{t}/scans", member: SCAN_MEMBER } });
  const MADE = "blob:made-1";
  let create: ReturnType<typeof vi.fn>;
  let revoke: ReturnType<typeof vi.fn>;
  let clicked: { download: string; href: string }[];
  let clickFails: boolean;

  beforeEach(() => {
    create = vi.fn(() => MADE);
    revoke = vi.fn();
    clicked = [];
    clickFails = false;
    URL.createObjectURL = create as unknown as typeof URL.createObjectURL;
    URL.revokeObjectURL = revoke as unknown as typeof URL.revokeObjectURL;
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      clicked.push({ download: this.download, href: this.href });
      if (clickFails) throw new Error("click failed");
    });
  });

  const open = (handlers: Record<string, Handler>, resources = WITH_CONTENT, body: Record<string, unknown> = { file_name: "dune.pdf" }) =>
    mount({ [`GET ${SCAN_PATH}`]: read(body), ...handlers }, { className: "Scan", id: "s1", resources });
  const bytes = () => new Response("scan bytes", { headers: { "Content-Type": "application/pdf" } });
  const press = async () => userEvent.click(await screen.findByRole("button", { name: "Download" }));

  it("sends the token, saves the blob under the file name through a download link and revokes its URL once", async () => {
    const { fetchFn } = open({ [`GET ${SCAN_PATH}/content`]: bytes });
    await press();
    await waitFor(() => expect(revoke).toHaveBeenCalledExactlyOnceWith(MADE));
    expect(clicked, "one click, on a link to the made URL").toEqual([{ download: "dune.pdf", href: MADE }]);
    const sent = fetchFn.mock.calls.map(([input, init]) => new Request(input, init)).find((r) => new URL(r.url).pathname === `${SCAN_PATH}/content`);
    expect(sent?.headers.get("Authorization")).toBe("Bearer tok");
  });

  it("saves under the id when the aggregate has no file name", async () => {
    open({ [`GET ${SCAN_PATH}/content`]: bytes }, WITH_CONTENT, {});
    await press();
    await waitFor(() => expect(clicked).toHaveLength(1));
    expect(clicked[0]?.download).toBe("s1");
  });

  it("revokes the URL when the click throws", async () => {
    clickFails = true;
    open({ [`GET ${SCAN_PATH}/content`]: bytes });
    await press();
    await waitFor(() => expect(revoke).toHaveBeenCalledExactlyOnceWith(MADE));
    expect((await screen.findByRole("alert")).textContent, "the failure is shown").toBeTruthy();
  });

  it("shows the refusal of a 404, with no Reload and no URL made", async () => {
    open({ [`GET ${SCAN_PATH}/content`]: () => problem(404, "https://x.test/problems/not-found", "Not found") });
    await press();
    expect((await screen.findByRole("alert")).textContent).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Reload" })).toBeNull();
    expect(create).not.toHaveBeenCalled();
  });

  it("offers no Download to a class without a content route", async () => {
    open({}, NO_CONTENT);
    await screen.findByText("dune.pdf");
    expect(screen.queryByRole("button", { name: "Download" })).toBeNull();
  });
});
