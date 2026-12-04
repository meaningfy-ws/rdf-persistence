# Upstream issue draft: FastAPI and opentelemetry-api 1.46.0

Status: **not posted; already reported upstream.** The owner approved posting it (2026-12-04), but
FastAPI accepts problems only as Discussions, and the same break was reported there the same day:
https://github.com/fastapi/fastapi/discussions/16870 and
https://github.com/fastapi/fastapi/discussions/16872. A third report would only duplicate them
(design.md D-14). The draft is kept below as the record of what was checked.

---

**Title:** Native telemetry fails on every request with opentelemetry-api 1.46.0 (`get_logger()` takes 1 positional argument)

**Versions:** fastapi 0.162.0, opentelemetry-api 1.46.0, Python 3.12.

**What happens:** with opentelemetry-api 1.46.0 installed, every request through the ASGI app
raises:

```text
File ".../fastapi/telemetry/_asgi.py", line 332, in __call__
    logger=_logs.get_logger(
TypeError: get_logger() takes 1 positional argument but 3 positional arguments (and 1 keyword-only argument) were given
```

**Why:** `fastapi/telemetry/_asgi.py:332-337` calls

```python
_logs.get_logger("fastapi", __version__, config["logger_provider"], schema_url=_SCHEMA_URL)
```

opentelemetry-api 1.45.x declares `get_logger(instrumenting_module_name, instrumenting_library_version="", logger_provider=None, schema_url=None, attributes=None)`;
1.46.0 declares `get_logger(name, *, version=None, schema_url=None, attributes=None, logger_provider=None)`,
so the version and the provider can no longer be passed by position.

**Reproduce:**

```bash
uv run --no-project --with fastapi==0.162.0 --with opentelemetry-api==1.46.0 --with httpx python -c "
import fastapi, fastapi.testclient as t
app = fastapi.FastAPI()
app.get('/')(lambda: {})
print(t.TestClient(app).get('/').status_code)"
```

**Suggested fix:** pass them by keyword, which both versions accept:
`_logs.get_logger("fastapi", version=__version__, logger_provider=config["logger_provider"], schema_url=_SCHEMA_URL)`
(1.45.x names the second parameter `instrumenting_library_version`, so a keyword call that works on
both may need a version check, or a lower bound of 1.46 for opentelemetry-api).

**Workaround meanwhile:** `opentelemetry-api<1.46`.

---

Note for the owner: the lead ran the reproduction as written on 2026-12-04: `200` with
opentelemetry-api 1.45.2, the `TypeError` above with 1.46.0. The suggested-fix paragraph is a
proposal, not a tested patch.
