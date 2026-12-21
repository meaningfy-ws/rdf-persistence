## ADDED Requirements

### Requirement: The testkit serves an application on a loopback port

`rdf_persistence.testkit.serve_on_loopback(build, ceiling=10.0)` SHALL be a context manager that
calls `build` in a server thread, serves the ASGI application it returns with uvicorn on a free
port of 127.0.0.1, gives a handle with the `base_url` and the built `app` once the server has
started, and stops the server and joins its thread on exit. It SHALL raise `LoopbackError` naming
the port when the server does not start within `ceiling` seconds, naming the error when `build` or
the server raises, and naming the thread when it is still alive after the stop, which it waits for at least 10 seconds, or `ceiling` if longer.
uvicorn SHALL come with the extra `rdf-persistence[testkit]`, and importing
`rdf_persistence.testkit` SHALL not import uvicorn (DEC-5).

#### Scenario: an installed service over HTTP
- **GIVEN** a `build` that returns a FastAPI application made with `install_service` over the
  testkit's fakes
- **WHEN** a test enters `serve_on_loopback(build)` and reads `/openapi.json` from its `base_url`
- **THEN** the answer is 200 with the application's document, and after the exit nothing listens on
  the port and the server thread is gone

#### Scenario: an application that fails to build
- **GIVEN** a `build` that raises `ValueError("bad")`
- **WHEN** a test enters `serve_on_loopback(build)`
- **THEN** it raises `LoopbackError` naming `ValueError: bad`

#### Scenario: a server that does not start in time
- **GIVEN** a `build` that returns 0.3 seconds after it is called, longer than a `ceiling` of 0.2
  seconds and shorter than twice it
- **WHEN** a test enters `serve_on_loopback(build, ceiling=0.2)`
- **THEN** it raises `LoopbackError` naming `127.0.0.1` and the port

#### Scenario: the testkit loads without the server
- **WHEN** a fresh interpreter imports `rdf_persistence.testkit`
- **THEN** `uvicorn` is not in `sys.modules`
