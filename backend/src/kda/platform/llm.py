"""The gateway client, shared by every slice that talks to a language model.

Infrastructure rather than a capability, like the database session: it opens a connection and
knows nothing about what is asked over it. It moved here from `curriculum_authoring` when a
second slice needed one, because the alternative was reaching into that slice's internals -
which the architecture contracts forbid, and rightly.
"""

import httpx


def build_client(
    base_url: str,
    api_key: str,
    timeout_seconds: float,
    transport: httpx.BaseTransport | None = None,
) -> httpx.Client:
    """A key, if there is one, goes in a header and nowhere else.

    An empty key is allowed rather than refused. OmniRoute runs locally and needs no
    credentials by default, so demanding one would block the configuration this project
    actually uses. The header is simply omitted when there is nothing to send, which is also
    what a hosted gateway will reject clearly if a key was needed after all.

    `transport` exists so a test can exercise this function itself - the base URL handling
    especially, since a gateway whose endpoint carries a path prefix would 404 every call if
    that prefix were dropped. It is None in every other caller.
    """
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    return httpx.Client(
        base_url=base_url.rstrip("/"),
        timeout=timeout_seconds,
        transport=transport,
        headers=headers,
    )
