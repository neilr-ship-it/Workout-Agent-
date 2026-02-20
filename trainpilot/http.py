from __future__ import annotations

import json
from typing import Any
from urllib.request import Request, urlopen


def get_json(url: str, headers: dict[str, str] | None = None) -> Any:
    req = Request(url=url, method="GET")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    with urlopen(req, timeout=30) as res:  # nosec: B310 - URLs are fixed provider endpoints
        return json.loads(res.read().decode("utf-8"))


def post_json(url: str, body: dict[str, Any], headers: dict[str, str] | None = None) -> Any:
    req = Request(url=url, data=json.dumps(body).encode("utf-8"), method="POST")
    req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    with urlopen(req, timeout=30) as res:  # nosec: B310 - URLs are fixed provider endpoints
        return json.loads(res.read().decode("utf-8"))
