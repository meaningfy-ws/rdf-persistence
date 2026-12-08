// tag::client[]
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router";

import type { paths } from "../api/paths";
import { useResource } from "../domain/generated/rp_react";
import { ApiError, createRpClient, orThrow, versionOf } from "../domain/generated/rp_client";

const client = createRpClient<paths>({ baseUrl: location.origin, token: () => sessionStorage.getItem("rp-token") ?? undefined });
// end::client[]

// tag::save[]
// S4: the assignees of a book under an assignable workflow, one principal per line.
export function Assignees() {
  const { t = "", id = "" } = useParams();
  const queries = useQueryClient();
  const book = useResource("Book", id);
  const [text, setText] = useState("");
  const [edited, setEdited] = useState(false);
  // The book's version when the assignees were read: a save is against what the user saw, not a later refetch.
  const [version, setVersion] = useState<string>();
  const seeded = useRef<unknown>(undefined);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const changes = useQuery({
    queryKey: ["assignments", t, id],
    queryFn: async () =>
      orThrow(await client.GET("/libraries/{t}/books/{aggregate_id}/assignments", { params: { path: { t, aggregate_id: id } } })).assignments,
  });
  useEffect(() => {
    // The version is the first one read, whether or not the user has typed already: Save waits for the read, not for the typing.
    if (book.version !== undefined) setVersion((read) => read ?? book.version);
  }, [book.version]);
  useEffect(() => {
    // Seed the text once the assignees are read; a later read replaces it only while the user has typed nothing.
    if (changes.data === undefined || edited || seeded.current === changes.data) return;
    seeded.current = changes.data;
    setText((changes.data.at(-1)?.assigned_to ?? []).join("\n"));
  }, [changes.data, edited]);

  const save = async () => {
    setMessage("");
    setFailed(false);
    try {
      const outcome = await client.PUT("/libraries/{t}/books/{aggregate_id}/assignees", {
        params: { path: { t, aggregate_id: id }, header: { "If-Match": version ?? "" } },
        body: { assigned_to: text.split("\n").map((line) => line.trim()).filter((line) => line !== "") },
      });
      orThrow(outcome);
      setVersion(versionOf(outcome.response));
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
        <textarea
          value={text}
          onChange={(event) => {
            setEdited(true);
            setText(event.target.value);
          }}
        />
      </label>
      <button type="button" disabled={version === undefined || changes.data === undefined} onClick={() => void save()}>
        Save
      </button>
      {message !== "" && <p role={failed ? "alert" : "status"}>{message}</p>}
    </>
  );
}
