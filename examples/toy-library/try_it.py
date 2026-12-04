"""Call the toy library in process: no server, no network."""

import asyncio

import httpx
from app import ISSUER, app, signer


def bearer(sub: str, roles: list[str]) -> dict[str, str]:
    """The Authorization header of the user `sub`, with the global roles `roles`."""
    return {"Authorization": f"Bearer {signer.issue(sub=sub, roles=roles)}"}


async def main() -> None:
    # Only a founder may create a library (tenant_creator_roles); Rita has no global role
    ada, rita = bearer("ada", ["founder"]), bearer("rita", [])
    async with app.router.lifespan_context(app):  # the service's start-up
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://toy") as client:
            # Ada creates a library: she becomes its librarian (creator_role)
            created = await client.post(
                "/libraries",
                json={"label": "Ghent", "root": {"description": "Books for all.", "city": "Ghent"}},
                headers=ada,
            )
            library, library_iri = created.headers["location"], created.json()["id"]
            print("library", created.status_code, library)

            # Ada adds a book: it starts in the workflow's initial state
            book = await client.post(
                f"{library}/books",
                json={"label": "Dune", "description": "A planet.", "author": ["Frank Herbert"]},
                headers=ada,
            )
            path = book.headers["location"]
            print("book", book.status_code, book.json()["workflow_status"])

            # Ada sends it to review: draft -> in_review is a librarian's move
            moved = await client.post(
                f"{path}/transitions",
                json={"target_state": "in_review"},
                headers={**ada, "If-Match": book.headers["etag"]},
            )
            print("ada: in_review", moved.status_code)

            # Ada grants Rita the reviewer role on the library
            grants = await client.get(f"{library}/grants", headers=ada)
            grant_set = grants.json()
            grant_set["grants"].append(
                {"assignee": f"{ISSUER}/users/rita", "target": library_iri, "role": "reviewer"}
            )
            granted = await client.put(
                f"{library}/grants",
                json=grant_set,
                headers={**ada, "If-Match": grants.headers["etag"]},
            )
            print("grant rita reviewer", granted.status_code)

            # Rita reads the book, may not edit it, and accepts it
            read = await client.get(path, headers=rita)
            etag = read.headers["etag"]
            print(
                "rita reads",
                read.status_code,
                read.json()["workflow_status"],
                "held roles:",
                read.headers["held-roles"],
            )
            edit = await client.put(path, json=read.json(), headers={**rita, "If-Match": etag})
            print("rita edits", edit.status_code)
            refused = await client.post(
                f"{path}/transitions",
                json={"target_state": "accepted"},
                headers={**ada, "If-Match": etag},
            )
            print("ada: accepted", refused.status_code)
            accepted = await client.post(
                f"{path}/transitions",
                json={"target_state": "accepted"},
                headers={**rita, "If-Match": etag},
            )
            print("rita: accepted", accepted.status_code)

            # The moves made so far, oldest first
            moves = await client.get(f"{path}/transitions", headers=ada)
            print("moves", moves.status_code, moves.json()["total"])

            final = await client.get(path, headers=ada)
            print("book", final.json()["workflow_status"])


asyncio.run(main())
