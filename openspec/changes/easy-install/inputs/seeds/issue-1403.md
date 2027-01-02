Part of #1401.

## The need

A developer who wants to try the toolkit in an existing project meets four obstacles (0.44.0):

1. **It is not on a package index.** The dependency is a git address, which some companies do not allow.
2. **Two pages give two answers.** The first-API tutorial pins a release tag. *Install and lay out the application* installs the `develop` branch, which changes daily.
3. **Exact pins.** 14 of the 16 runtime dependencies are pinned with `==`, among them `fastapi`, `pydantic`, `httpx` and `boto3`. An application that needs another version of any of them cannot install the toolkit.
4. **The documentation is not online.** It must be built locally or read on GitHub, where the README says code samples are missing and many links break.

A smaller point: a runtime install brings 68 packages and takes about 167 MB, including the S3 client for applications that store no files.

## Proposal

- Publish releases to PyPI. The release workflow already builds and checks the wheel.
- Give compatible ranges to the libraries an application also uses, and test the lowest and the newest version of each. Keep exact versions in the lock file, where they belong.
- Use one install instruction everywhere: the released version.
- Publish the Antora site, with the version shown.
- See whether the S3 client can become an extra, as `events`, `mcp` and `graphql` are.

## Done when

`uv add rdf-persistence` works in a new project and in one that already uses FastAPI at another supported version, and the README links to an online documentation site.

## Questions

- Is the project ready to be public on PyPI while it is pre-1.0? Recommended: yes, marked alpha, as the classifier already says.
- Is an exact pin there for a known reason? Keep those, with the reason beside them.

