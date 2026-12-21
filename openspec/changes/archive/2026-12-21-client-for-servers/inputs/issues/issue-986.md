# #986 feat: serve a service on a loopback port from the testkit
The toolkit's client lane serves the toy over real HTTP on a free loopback port with uvicorn
(`tests/integration/client/loopback.py` at v0.40.0), but the helper lives in the toolkit's tests,
not in `rdf_persistence.testkit` (whose only 0.40.0 change is its manifest). A consumer that runs its
front end's integration tests against its real routes over the toolkit's in-memory fakes writes the
same launcher again (start on a free port, wait until started, fail naming the port, stop cleanly).

**Ask:** expose that launcher in the testkit, taking any FastAPI application built with
`install_service`.

**Consumer meanwhile:** its own launcher in its test code.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

