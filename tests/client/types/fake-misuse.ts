// Compile-time checks of the fake over the toy's served document (client-for-servers D-6).
// Nothing here runs: `tsc` must refuse each line marked `@ts-expect-error` (an unused directive is itself an error).
import { createRpFake } from "../../fixtures/library/web/src/domain/generated/rp_client_fake.js";
import type { paths } from "../paths.js";

const fake = createRpFake<paths>({ baseUrl: "http://localhost" });

fake.answer("/libraries/{t}/books/{aggregate_id}", "get", 200, { id: "b1", label: "Dune" });

// @ts-expect-error a path the toy does not serve
fake.answer("/libraries/{t}/shelves", "get", 200, {});

// @ts-expect-error a status the operation does not document
fake.answer("/libraries/{t}/books/{aggregate_id}", "get", 201, { id: "b1", label: "Dune" });

// @ts-expect-error a body of another type than the status's
fake.answer("/libraries/{t}/books/{aggregate_id}", "get", 200, { name: "not a book" });
