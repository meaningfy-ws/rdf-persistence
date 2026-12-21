import { useState } from "react";
import { useParams } from "react-router";

import type { paths } from "../api/paths";
import { ApiError, orThrow } from "../domain/generated/rp_client";
import { useRpClient } from "../domain/generated/rp_react";

// S6: an administrator exports the library as one archive.
export function Export() {
  const { t = "" } = useParams();
  const client = useRpClient<paths>();
  const [problem, setProblem] = useState<string | undefined>();

  const download = async () => {
    setProblem(undefined);
    try {
      const archive = orThrow(
        await client.GET("/libraries/{t}/dump", { params: { path: { t } }, parseAs: "blob" }),
      ) as Blob;
      const link = document.createElement("a");
      link.href = URL.createObjectURL(archive);
      link.download = `${t}.tar.gz`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (error) {
      setProblem(error instanceof ApiError ? "The library was not exported." : String(error));
    }
  };

  return (
    <>
      <h1>Export</h1>
      <button type="button" onClick={() => void download()}>
        Download the archive
      </button>
      {problem !== undefined && <p role="alert">{problem}</p>}
    </>
  );
}
