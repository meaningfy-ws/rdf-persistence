# #947 perf: bound the memory of file uploads and tenant dumps

**Why.** The file and dump routes hold whole files in memory and do some work on the event loop.
An upload holds about 8.5 times the file while it is parsed (DD-26), so the default
`max_file_bytes` was lowered to 32 MiB instead of building a streaming port in the stage. A few
clean-up paths wait for the sweep or the garbage collector.

**What.**

- [ ] The dump off the event loop (RISK-11): `tenant_dump` takes an async stream, then the dump
  route writes in a thread. Why: a large dump spills to disk on the loop.
- [ ] A streaming `FileStore` port (RISK-5, DD-26): `put` and `get` over streams, then the file
  routes stream. Why: memory per upload is bounded only by `max_file_bytes`.
- [ ] A cancelled upload deletes its blob, and the dump's buffer closes when the response is never
  sent (stage 5 review, L4 S1, S3). Why: both now wait for the sweep or the garbage collector.
- [ ] One session for a file replacement (stage 5 review, L4 S5) and no keyword dict for `store`
  (L4 S4). Why: four sessions check the class three times.

From: split-the-api-kit (archived)



