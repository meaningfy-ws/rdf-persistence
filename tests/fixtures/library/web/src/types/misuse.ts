import type { paths } from "../api/paths";
import { defineResources } from "../domain/generated/rp_react/resources";

// TC-2.1-7: a path the served document does not have is refused at compile time. `make typecheck-web`
// passes only while the directive below is needed; removing it makes the compiler fail on this line.
export const misused = defineResources<paths>({
  Book: {
    // @ts-expect-error "/libraries/{t}/nope" is not a path of the toy's served document
    collection: "/libraries/{t}/nope",
    member: "/libraries/{t}/books/{aggregate_id}",
  },
});
