// tag::client[]
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useParams } from "react-router";

import type { paths } from "../api/paths";
import { useResource } from "../domain/generated/rp_react";
import { ApiError, createRpClient, orThrow } from "../domain/generated/rp_client";

const client = createRpClient<paths>({ baseUrl: location.origin, token: () => sessionStorage.getItem("rp-token") ?? undefined });
// end::client[]

// tag::save[]
// S4: the assignees of a book under an assignable workflow, one principal per line.
export function Assignees() {
  const { t = "", id = "" } = useParams();
  const queries = useQueryClient();
  const book = useResource("Book", id);
  const [text, setText] = useState("");
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const changes = useQuery({
    queryKey: ["assignments", t, id],
    queryFn: async () =>
      orThrow(await client.GET("/libraries/{t}/books/{aggregate_id}/assignments", { params: { path: { t, aggregate_id: id } } })).assignments,
  });
  const current = changes.data?.at(-1)?.assigned_to ?? [];
  useEffect(() => setText(current.join("\n")), [changes.data]);

  const save = async () => {
    setMessage("");
    setFailed(false);
    try {
      orThrow(
        await client.PUT("/libraries/{t}/books/{aggregate_id}/assignees", {
          params: { path: { t, aggregate_id: id }, header: { "If-Match": book.version ?? "" } },
          body: { assigned_to: text.split("\n").map((line) => line.trim()).filter((line) => line !== "") },
        }),
      );
      await queries.invalidateQueries({ queryKey: ["assignments", t, id] });
      await queries.invalidateQueries({ queryKey: ["rp", "Book", "member", id] });
      setMessage("Saved");
    } catch (error) {
      setFailed(true);
      setMessage(error instanceof ApiError ? (error.problem?.title ?? error.message) : "The assignees were not saved.");
    }
  };
  // end::save[]

  return (
    <>
      <h1>Assignees</h1>
      {changes.isError && <p role="alert">The assignees could not be read.</p>}
      <label>
        Assignees (one principal per line)
        <textarea value={text} onChange={(event) => setText(event.target.value)} />
      </label>
      <button type="button" disabled={book.version === undefined} onClick={() => void save()}>
        Save
      </button>
      {message !== "" && <p role={failed ? "alert" : "status"}>{message}</p>}
    </>
  );
}
