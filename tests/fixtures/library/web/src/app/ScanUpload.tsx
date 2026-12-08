import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useNavigate, useParams } from "react-router";

import type { paths } from "../api/paths";
import { ApiError, createRpClient, memberIdOf, orThrow, upload } from "../domain/generated/rp_client";
import { useResource, useResourceList } from "../domain/generated/rp_react";
import { libraryPath } from "./pages";

const client = createRpClient<paths>({ baseUrl: location.origin, token: () => sessionStorage.getItem("rp-token") ?? undefined });

/** The content of a scan, fetched with the token and offered as a download (the layer's detail offers none). */
export function ScanContent() {
  const { t = "", id = "" } = useParams();
  const name = useResource("Scan", id).body?.file_name;
  const [url, setUrl] = useState<string>();
  const [error, setError] = useState<string>();
  useEffect(() => {
    let made: string | undefined;
    let gone = false;
    client
      .GET("/libraries/{t}/scans/{aggregate_id}/content", { params: { path: { t, aggregate_id: id } }, parseAs: "blob" })
      .then((result) => {
        if (gone) return;
        made = URL.createObjectURL(orThrow(result));
        setUrl(made);
      })
      .catch(() => {
        if (!gone) setError("The content could not be read.");
      });
    return () => {
      gone = true;
      setUrl(undefined);
      if (made !== undefined) URL.revokeObjectURL(made);
    };
  }, [t, id]);
  return (
    <>
      <h1>Scan content</h1>
      {error !== undefined && <p role="alert">{error}</p>}
      {url !== undefined && (
        <a href={url} download={typeof name === "string" ? name : "scan"}>
          {`Download ${typeof name === "string" ? name : "the scan"}`}
        </a>
      )}
    </>
  );
}

// S2: upload a file as a scan of a book.
export function ScanUpload() {
  const { t = "" } = useParams();
  const open = useNavigate();
  const books = useResourceList("Book");
  const [label, setLabel] = useState("");
  const [book, setBook] = useState("");
  const [file, setFile] = useState<File>();
  const [error, setError] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (file === undefined) return setError("Choose a file.");
    try {
      const document = { label, ...(book ? { scan_of: book } : {}) };
      const made = await client.POST("/libraries/{t}/scans", { params: { path: { t } }, ...upload(file, file.name, document) });
      orThrow(made);
      open(libraryPath(t, `scans/${memberIdOf(made.response)}`));
    } catch (failure) {
      setError(failure instanceof ApiError ? (failure.problem?.detail ?? failure.message) : "The upload failed.");
    }
  }

  return (
    <>
      <h1>Upload a scan</h1>
      <form onSubmit={submit}>
        <label>
          Label
          <input value={label} onChange={(e) => setLabel(e.target.value)} required />
        </label>
        <label>
          Scan of
          <select value={book} onChange={(e) => setBook(e.target.value)}>
            <option value="" />
            {books.items.map((item) => (
              <option key={item.id} value={item.id}>{String(item.label ?? item.id)}</option>
            ))}
          </select>
        </label>
        <label>
          File
          <input type="file" onChange={(e) => setFile(e.target.files?.[0])} />
        </label>
        {error !== undefined && <p role="alert">{error}</p>}
        <button type="submit">Upload</button>
      </form>
    </>
  );
}
