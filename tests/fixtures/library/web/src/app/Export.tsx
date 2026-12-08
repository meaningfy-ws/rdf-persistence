import { useState } from "react";
import { useParams } from "react-router";

import type { paths } from "../api/paths";
import { ApiError, createRpClient, orThrow } from "../domain/generated/rp_client";

const client = createRpClient<paths>({
  baseUrl: location.origin,
  token: () => sessionStorage.getItem("rp-token") ?? undefined,
});

// S6: an administrator exports the library as one archive.
export function Export() {
  const { t = "" } = useParams();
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
