// What a refused write looks like, shared by the components that write (internal, not exported from the index).
import { SILENT } from "./common";
import type { Refused } from "./common";

/** The refusal as an alert; after a conflict, with a Reload button when the caller can reload. */
export function Refusal({ refused, onReload }: { refused: Refused; onReload?: () => void }) {
  return (
    <>
      <p role="alert">{refused.text || SILENT}</p>
      {refused.conflict && onReload && (
        <button type="button" onClick={onReload}>
          Reload
        </button>
      )}
    </>
  );
}
