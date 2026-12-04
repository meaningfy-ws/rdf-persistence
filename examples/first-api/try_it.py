"""Call the first API in process: no server, no network."""

import asyncio

import httpx
from app import app, signer


async def main() -> None:
    headers = {"Authorization": f"Bearer {signer.issue(sub='ada', roles=['founder'])}"}
    async with app.router.lifespan_context(app):  # the service's start-up
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://first-api") as client:
            created = await client.post(
                "/libraries",
                json={"label": "Ghent", "root": {"description": "Books for all."}},
                headers=headers,
            )
            library = created.headers["location"]
            print("create library", created.status_code, library)

            added = await client.post(
                f"{library}/books",
                json={"label": "Dune", "description": "A planet.", "authors": ["Frank Herbert"]},
                headers=headers,
            )
            book = added.headers["location"]
            print("create book", added.status_code, book)

            read = await client.get(book, headers=headers)
            print("read book", read.status_code, read.json()["label"], read.json()["authors"])


asyncio.run(main())
