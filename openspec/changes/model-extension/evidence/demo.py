"""Acceptance demo: the toy's ReviewComment through POST .../comments (fields)."""

import asyncio
import json

from rdf_persistence.core.domain.media import JSON
from tests.scene import Scene, commenting_rules, grant_role
from tests.toy_service import ToyService


async def main() -> None:
    toy = ToyService(rules=commenting_rules())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        s = await Scene.set_up(toy, http)
        await grant_role(s, "pat", "reviewer")
        h = s.headers("pat", **{"Content-Type": JSON})

        async def show(label, body):
            r = await http.post(f"{s.book}/comments", headers=h, json=body)
            print(f"\n## {label}\nPOST {s.book}/comments\n{json.dumps(body)}\n-> {r.status_code}")
            print(json.dumps(r.json(), indent=1)[:900])

        await show("with fields", {"body_value": "Cite this", "fields": {"severity": "major"}})
        await show("without fields", {"body_value": "Plain"})
        await show("toolkit key in fields", {"body_value": "hi", "fields": {"body_value": "y"}})
        await show("fields not an object", {"body_value": "hi", "fields": "major"})
        r = await http.get(f"{s.book}/comments", headers=s.headers("pat"))
        print("\n## the thread\n", json.dumps([(c["body_value"], c.get("severity")) for c in r.json()["comments"]]))
        doc = (await http.get("/openapi.json")).json()
        print("\n## openapi CommentRequest.fields:", doc["components"]["schemas"]["CommentRequest"]["properties"]["fields"])


asyncio.run(main())
