import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { paths } from "../api/paths";
import { createRpClient } from "../domain/generated/rp_client";
import { Discussion, Transitions } from "../domain/generated/rp_react/panels";
import { RpLayerProvider, defineResources, useBehaviour } from "../domain/generated/rp_react/index";

// The toy's served shapes and context, the documents the service serves at /shapes.ttl and /context.jsonld.
const GENERATED = resolve(dirname(fileURLToPath(import.meta.url)), "../../../domain/generated");
const SHAPES = readFileSync(resolve(GENERATED, "shapes.ttl"), "utf-8");
const CONTEXT = readFileSync(resolve(GENERATED, "context.jsonld"), "utf-8");

const BASE = "http://svc.test";
const BOOK_PATH = "/libraries/t1/books/b1";
const WORKFLOW = "https://example.org/ns/library/workflows/review";
const RESOURCES = defineResources<paths>({
  Book: {
    collection: "/libraries/{t}/books",
    member: "/libraries/{t}/books/{aggregate_id}",
    comments: "/libraries/{t}/books/{aggregate_id}/comments",
    transitions: "/libraries/{t}/books/{aggregate_id}/transitions",
  },
});
const BARE = defineResources<paths>({
  Book: { collection: "/libraries/{t}/books", member: "/libraries/{t}/books/{aggregate_id}" },
});

const edge = (from_state: string, to_state: string, extra: Record<string, unknown> = {}) => ({
  from_state,
  to_state,
  transition_roles: ["reviewer"],
  ...extra,
});

/** The toy's `workflows.json`: a review workflow followed by Book; `served` says whether its moves route is mounted. */
const workflows = (served = true) => ({
  workflows: [
    {
      workflow_name: "review",
      workflow_transitions: [
        edge("draft", "in_review"),
        edge("in_review", "accepted"),
        edge("in_review", "draft", { comment_required: true }),
        edge("accepted", "draft", { transition_roles: ["librarian"] }),
      ],
    },
  ],
  followed_by: [{ class_name: "Book", workflow_name: "review", moves_served: served }],
});

const problem = (status: number, type: string, title: string) =>
  Response.json({ type, title, status }, { status, headers: { "Content-Type": "application/problem+json" } });

const IN_REVIEW = { label: "Dune", workflow_status: `${WORKFLOW}/in_review` };

/** The member as the service serves it, with its version, allowed actions and the roles the caller holds on it. */
const read = (roles: string, body: Record<string, unknown> = IN_REVIEW) => () =>
  Response.json(body, { headers: { ETag: '"v3"', "Allowed-Actions": "read, modify", "Held-Roles": roles } });

interface Sent {
  method: string;
  path: string;
  search: URLSearchParams;
  ifMatch: string | null;
  body: unknown;
}
type Handler = (sent: Sent) => Response;

/** Shows the behaviour's status, to wait on the served files without a fixed sleep. */
function Probe() {
  return <span data-testid="probe">{useBehaviour().status}</span>;
}

function mount(handlers: Record<string, Handler>, options: { served?: boolean; followed?: boolean; resources?: typeof RESOURCES } = {}) {
  const seen: Sent[] = [];
  const files: Record<string, string> = {
    "/shapes.ttl": SHAPES,
    "/context.jsonld": CONTEXT,
    "/workflows.json": JSON.stringify(options.followed === false ? { workflows: [], followed_by: [] } : workflows(options.served)),
  };
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    const url = new URL(request.url);
    if (files[url.pathname] !== undefined) return new Response(files[url.pathname]);
    const text = request.method === "GET" ? "" : await request.text();
    const sent: Sent = {
      method: request.method,
      path: url.pathname,
      search: url.searchParams,
      ifMatch: request.headers.get("If-Match"),
      body: text === "" ? undefined : JSON.parse(text),
    };
    seen.push(sent);
    const handler = handlers[`${sent.method} ${sent.path}`];
    return handler ? handler(sent) : new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchFn);
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const client = createRpClient<paths>({ baseUrl: BASE, token: () => "tok", fetch: fetchFn });
  render(
    <QueryClientProvider client={queries}>
      <RpLayerProvider client={client} resources={options.resources ?? RESOURCES} params={{ t: "t1" }} baseUrl={BASE} token={() => "tok"}>
        <Probe />
        <Transitions className="Book" id="b1" />
        <Discussion className="Book" id="b1" />
      </RpLayerProvider>
    </QueryClientProvider>,
  );
  return { seen, of: (method: string, path: string) => seen.filter((s) => s.method === method && s.path === path) };
}

const HISTORY = {
  transitions: [
    { from_state_iri: `${WORKFLOW}/draft`, to_state: "in_review", ended_at_time: "2026-12-01T10:00:00Z" },
    { from_state_iri: `${WORKFLOW}/in_review`, to_state: "draft", ended_at_time: "2026-12-02T10:00:00Z" },
  ],
};
const THREAD = {
  comments: [
    { id: "https://x.test/c/1", body_value: "First thought", motivated_by: "commenting" },
    { id: "https://x.test/c/2", body_value: "A reply", replies_to: "https://x.test/c/1", motivated_by: "replying" },
  ],
};
const quiet = {
  [`GET ${BOOK_PATH}/transitions`]: () => Response.json({ transitions: [] }),
  [`GET ${BOOK_PATH}/comments`]: () => Response.json({ comments: [] }),
};

beforeEach(() => {
  vi.spyOn(console, "warn").mockImplementation(() => undefined); // the reader warns of the toy's unnamed properties
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the moves", () => {
  // TC-2.6-1
  it("offers a move to each state the held roles reach, and asks a comment first where one is required", async () => {
    mount({ [`GET ${BOOK_PATH}`]: read("reviewer"), ...quiet });
    expect(await screen.findByRole("button", { name: "Move to accepted" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Move to draft" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Move to in_review" }), "an edge from another state").toBeNull();
    expect(screen.getAllByRole("textbox", { name: "Comment for draft" }), "the comment is asked before the move").toHaveLength(1);
    expect((screen.getByRole("button", { name: "Move to draft" }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole("button", { name: "Move to accepted" }) as HTMLButtonElement).disabled).toBe(false);
  });

  // DD-12 A: the service serves the state as an IRI, a fragment IRI or a CURIE
  it.each([
    ["an IRI", `${WORKFLOW}/in_review`],
    ["a fragment IRI", "https://x.test/workflows/review#in_review"],
    ["a CURIE", "review:in_review"],
  ])("reads the state of the book served as %s", async (_form, status) => {
    mount({ [`GET ${BOOK_PATH}`]: read("reviewer", { label: "Dune", workflow_status: status }), ...quiet });
    expect(await screen.findByRole("button", { name: "Move to accepted" })).toBeTruthy();
  });

  // TC-2.6-2
  it("offers no move to a caller holding no role, and says so", async () => {
    mount({ [`GET ${BOOK_PATH}`]: read(""), ...quiet });
    expect((await screen.findByText("No move is open to you.")).tagName).toBe("P");
    expect(screen.queryByRole("button", { name: /^Move to/ })).toBeNull();
  });

  // TC-2.6-3
  it("moves against the version read and reads the book again", async () => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`POST ${BOOK_PATH}/transitions`]: () => Response.json(IN_REVIEW, { headers: { ETag: '"v4"' } }),
      ...quiet,
    });
    const button = await screen.findByRole("button", { name: "Move to accepted" });
    const before = of("GET", BOOK_PATH).length;
    await userEvent.click(button);
    await waitFor(() => expect(of("POST", `${BOOK_PATH}/transitions`)).toHaveLength(1));
    const [sent] = of("POST", `${BOOK_PATH}/transitions`);
    expect(sent?.ifMatch).toBe('"v3"');
    expect(sent?.body).toEqual({ target_state: "accepted" });
    await waitFor(() => expect(of("GET", BOOK_PATH).length).toBeGreaterThan(before));
  });

  it("sends the comment of a move that requires one", async () => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`POST ${BOOK_PATH}/transitions`]: () => Response.json(IN_REVIEW, { headers: { ETag: '"v4"' } }),
      ...quiet,
    });
    await userEvent.type(await screen.findByRole("textbox", { name: "Comment for draft" }), "Needs work");
    await userEvent.click(screen.getByRole("button", { name: "Move to draft" }));
    await waitFor(() => expect(of("POST", `${BOOK_PATH}/transitions`)).toHaveLength(1));
    expect(of("POST", `${BOOK_PATH}/transitions`)[0]?.body).toEqual({ target_state: "draft", comment: "Needs work" });
  });

  // DD-12 E: every move offers a comment, required only on a `comment_required` edge
  it.each([
    ["typed", "fine", { target_state: "accepted", comment: "fine" }],
    ["left empty", "", { target_state: "accepted" }],
  ])("sends the optional comment of a move when it is %s", async (_name, typed, expected) => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`POST ${BOOK_PATH}/transitions`]: () => Response.json(IN_REVIEW, { headers: { ETag: '"v4"' } }),
      ...quiet,
    });
    const box = await screen.findByRole("textbox", { name: "Comment for accepted" });
    if (typed !== "") await userEvent.type(box, typed);
    await userEvent.click(screen.getByRole("button", { name: "Move to accepted" }));
    await waitFor(() => expect(of("POST", `${BOOK_PATH}/transitions`)).toHaveLength(1));
    expect(of("POST", `${BOOK_PATH}/transitions`)[0]?.body).toEqual(expected);
  });

  it("tells of a change since the book was read, and Reload reads it again", async () => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`POST ${BOOK_PATH}/transitions`]: () => problem(412, "https://x.test/problems/precondition-failed", "Stale"),
      ...quiet,
    });
    await userEvent.click(await screen.findByRole("button", { name: "Move to accepted" }));
    expect((await screen.findByRole("alert")).textContent).toBe("This was changed since you opened it. Reloading discards your edits.");
    const before = of("GET", BOOK_PATH).length;
    await userEvent.click(screen.getByRole("button", { name: "Reload" }));
    await waitFor(() => expect(of("GET", BOOK_PATH).length).toBeGreaterThan(before));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it.each([
    ["has no transitions route", { resources: BARE }],
    ["follows no workflow", { followed: false }],
  ])("shows no workflow panel for a class that %s", async (_name, options) => {
    const { of } = mount({ [`GET ${BOOK_PATH}`]: read("reviewer"), ...quiet }, options);
    await waitFor(() => expect(screen.getByTestId("probe").textContent, "the served model is read").toBe("ready"));
    expect(screen.queryByRole("region", { name: "Workflow" }), "no panel").toBeNull();
    expect(screen.queryByText("No move is open to you.")).toBeNull();
    expect(screen.queryByRole("button", { name: /^Move to/ })).toBeNull();
    expect(of("GET", `${BOOK_PATH}/transitions`), "no history read").toHaveLength(0);
  });
});

describe("the history", () => {
  it("lists the moves oldest first, asking for twenty", async () => {
    const { of } = mount({ [`GET ${BOOK_PATH}`]: read("reviewer"), ...quiet, [`GET ${BOOK_PATH}/transitions`]: () => Response.json(HISTORY) });
    const rows = await screen.findAllByText(/→/);
    expect(rows.map((row) => row.textContent)).toEqual([expect.stringMatching(/^draft → in_review, /), expect.stringMatching(/^in_review → draft, /)]);
    expect(of("GET", `${BOOK_PATH}/transitions`)[0]?.search.get("limit")).toBe("20");
  });

  // DD-12 D: a stored move names its comment by IRI; the text is in the thread
  it("shows the comment of a move by finding transition_comment in the thread", async () => {
    const moves = {
      transitions: [
        { ...HISTORY.transitions[0], body_value: undefined, transition_comment: "https://x.test/c/10" },
        { ...HISTORY.transitions[1], transition_comment: "https://x.test/c/11" },
      ],
    };
    const thread = {
      comments: [
        { id: "https://x.test/c/10", body_value: "please review" },
        { id: "https://x.test/c/11", body_value: "fine" },
      ],
    };
    mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`GET ${BOOK_PATH}/transitions`]: () => Response.json(moves),
      [`GET ${BOOK_PATH}/comments`]: () => Response.json(thread),
    });
    const history = await screen.findByRole("list", { name: "History" });
    expect(await within(history).findByText("please review")).toBeTruthy();
    expect(within(history).getByText("fine")).toBeTruthy();
  });

  it("shows the moves without text, and asks for no thread, for a class with no comments route", async () => {
    const withoutComments = defineResources<paths>({
      Book: {
        collection: "/libraries/{t}/books",
        member: "/libraries/{t}/books/{aggregate_id}",
        transitions: "/libraries/{t}/books/{aggregate_id}/transitions",
      },
    });
    const moves = { transitions: [{ ...HISTORY.transitions[1], transition_comment: "https://x.test/c/11" }] };
    const { of } = mount(
      { [`GET ${BOOK_PATH}`]: read("reviewer"), [`GET ${BOOK_PATH}/transitions`]: () => Response.json(moves) },
      { resources: withoutComments },
    );
    const history = await screen.findByRole("list", { name: "History" });
    expect((await within(history).findAllByText(/→/)).length).toBe(1);
    expect(history.querySelectorAll("p"), "no text").toHaveLength(0);
    expect(of("GET", `${BOOK_PATH}/comments`), "no thread request").toHaveLength(0);
  });

  // TC-2.6-8, the panel half
  it("shows the history and no move button when the moves route is not served", async () => {
    mount({ [`GET ${BOOK_PATH}`]: read("reviewer"), ...quiet, [`GET ${BOOK_PATH}/transitions`]: () => Response.json(HISTORY) }, { served: false });
    expect((await screen.findAllByText(/→/)).length).toBe(2);
    expect(screen.queryByRole("button", { name: /^Move to/ })).toBeNull();
    expect(screen.queryByText("No move is open to you."), "no claim about moves that are not served").toBeNull();
  });
});

describe("the discussion", () => {
  // TC-2.6-4
  it("replies to a comment with its id as replies_to", async () => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`GET ${BOOK_PATH}/transitions`]: () => Response.json({ transitions: [] }),
      [`GET ${BOOK_PATH}/comments`]: () => Response.json(THREAD),
      [`POST ${BOOK_PATH}/comments`]: () => new Response(null, { status: 201, headers: { Location: `${BOOK_PATH}/comments/c3` } }),
    });
    const first = (await screen.findByText("First thought")).closest("li") as HTMLElement;
    expect(screen.getByText("A reply")).toBeTruthy();
    expect(of("GET", `${BOOK_PATH}/comments`)[0]?.search.get("limit")).toBe("50");
    await userEvent.click(within(first).getByRole("button", { name: "Reply" }));
    await userEvent.type(screen.getByRole("textbox", { name: "Comment" }), "Agreed");
    await userEvent.click(screen.getByRole("button", { name: "Post" }));
    await waitFor(() => expect(of("POST", `${BOOK_PATH}/comments`)).toHaveLength(1));
    expect(of("POST", `${BOOK_PATH}/comments`)[0]?.body).toEqual({ body_value: "Agreed", replies_to: "https://x.test/c/1" });
    await waitFor(() => expect((screen.getByRole("textbox", { name: "Comment" }) as HTMLTextAreaElement).value).toBe(""));
  });

  it("shows who said what, when, to whom, and about which references", async () => {
    const created = "2026-12-01T10:00:00Z";
    mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`GET ${BOOK_PATH}/transitions`]: () => Response.json({ transitions: [] }),
      [`GET ${BOOK_PATH}/comments`]: () =>
        Response.json({
          comments: [
            { id: "https://x.test/c/1", body_value: "First thought", motivated_by: "commenting", creator: "https://id.test/ann", created, comment_audience: ["editor", "reviewer"], comment_references: ["https://x.test/books/b9"] },
            { id: "https://x.test/c/2", body_value: "Unknown hand", motivated_by: "commenting", creator: "https://id.test/zed" },
          ],
          authors: [{ principal: "https://id.test/ann", display_name: "Ann Author" }],
        }),
    });
    const first = (await screen.findByText("First thought")).closest("li") as HTMLElement;
    expect(within(first).getByText("Ann Author")).toBeTruthy();
    expect(within(first).getByText(new Date(created).toLocaleString())).toBeTruthy();
    expect(within(first).getByText("editor, reviewer")).toBeTruthy();
    expect(within(first).getByText("b9")).toBeTruthy();
    const second = screen.getByText("Unknown hand").closest("li") as HTMLElement;
    expect(within(second).getByText("https://id.test/zed")).toBeTruthy();
  });

  it("posts a top-level comment with no replies_to", async () => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      ...quiet,
      [`POST ${BOOK_PATH}/comments`]: () => new Response(null, { status: 201 }),
    });
    await userEvent.type(await screen.findByRole("textbox", { name: "Comment" }), "Hello");
    await userEvent.click(screen.getByRole("button", { name: "Post" }));
    await waitFor(() => expect(of("POST", `${BOOK_PATH}/comments`)).toHaveLength(1));
    expect(of("POST", `${BOOK_PATH}/comments`)[0]?.body).toEqual({ body_value: "Hello" });
  });

  it("offers the roles of audience_roles held by the caller, and posts the checked roles and typed references", async () => {
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`GET ${BOOK_PATH}/transitions`]: () => Response.json({ transitions: [] }),
      [`GET ${BOOK_PATH}/comments`]: () => Response.json({ comments: [], audience_roles: ["editor", "reviewer", "owner"], caller_roles: ["reviewer", "editor"] }),
      [`POST ${BOOK_PATH}/comments`]: () => new Response(null, { status: 201 }),
    });
    await screen.findByRole("checkbox", { name: "editor" });
    expect(screen.getAllByRole("checkbox").map((c) => c.getAttribute("aria-label") ?? c.parentElement?.textContent)).toEqual(["editor", "reviewer"]);
    await userEvent.click(screen.getByRole("checkbox", { name: "reviewer" }));
    await userEvent.type(screen.getByRole("textbox", { name: "References (one IRI per line)" }), "https://x.test/b/1{enter}{enter}https://x.test/b/2");
    await userEvent.type(screen.getByRole("textbox", { name: "Comment" }), "Hello");
    await userEvent.click(screen.getByRole("button", { name: "Post" }));
    await waitFor(() => expect(of("POST", `${BOOK_PATH}/comments`)).toHaveLength(1));
    expect(of("POST", `${BOOK_PATH}/comments`)[0]?.body).toEqual({
      body_value: "Hello",
      comment_audience: ["reviewer"],
      comment_references: ["https://x.test/b/1", "https://x.test/b/2"],
    });
    await waitFor(() => expect((screen.getByRole("checkbox", { name: "reviewer" }) as HTMLInputElement).checked).toBe(false));
    expect((screen.getByRole("textbox", { name: "References (one IRI per line)" }) as HTMLTextAreaElement).value).toBe("");
  });

  it("shows no audience checkbox when the page names no roles", async () => {
    mount({ [`GET ${BOOK_PATH}`]: read("reviewer"), ...quiet });
    await screen.findByRole("textbox", { name: "Comment" });
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
  });

  it("tells a caller who may not comment", async () => {
    mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      ...quiet,
      [`POST ${BOOK_PATH}/comments`]: () => problem(403, "https://x.test/problems/forbidden", "Forbidden"),
    });
    await userEvent.type(await screen.findByRole("textbox", { name: "Comment" }), "Hello");
    await userEvent.click(screen.getByRole("button", { name: "Post" }));
    expect((await screen.findByRole("alert")).textContent).toBe("You may not comment here.");
  });

  it("shows a comment refused as a conflict as an alert, with no Reload", async () => {
    mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      ...quiet,
      [`POST ${BOOK_PATH}/comments`]: () => problem(409, "https://x.test/problems/conflict", "Conflict"),
    });
    await userEvent.type(await screen.findByRole("textbox", { name: "Comment" }), "Hello");
    await userEvent.click(screen.getByRole("button", { name: "Post" }));
    expect((await screen.findByRole("alert")).textContent, "the conflict text").toBe(
      "This was changed since you opened it. Reloading discards your edits.",
    );
    expect(screen.queryByRole("button", { name: "Reload" }), "the composer cannot reload").toBeNull();
  });

  it("adds the next page with Show more when a page is full", async () => {
    const page = (from: number) => ({
      comments: Array.from({ length: 50 }, (_, i) => ({ id: `https://x.test/c/${from + i}`, body_value: `Remark ${from + i}` })),
    });
    const { of } = mount({
      [`GET ${BOOK_PATH}`]: read("reviewer"),
      [`GET ${BOOK_PATH}/transitions`]: () => Response.json({ transitions: [] }),
      [`GET ${BOOK_PATH}/comments`]: (sent) => Response.json(sent.search.get("offset") === "50" ? { comments: [{ id: "https://x.test/c/last", body_value: "Last remark" }] } : page(0)),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Show more" }));
    expect(await screen.findByText("Last remark")).toBeTruthy();
    expect(screen.getByText("Remark 0")).toBeTruthy();
    expect(of("GET", `${BOOK_PATH}/comments`).map((s) => s.search.get("offset"))).toContain("50");
    expect(screen.queryByRole("button", { name: "Show more" }), "the last page was short").toBeNull();
  });
});
