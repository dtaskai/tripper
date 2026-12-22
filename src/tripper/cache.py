"""Per-trip cache of raw API responses, so refinements only re-search what changed."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Callable

SECRET_PARAMS = {"api_key", "key"}


def cache_key(kind: str, params: dict) -> str:
    clean = {k: v for k, v in sorted(params.items()) if k not in SECRET_PARAMS}
    digest = hashlib.sha1(json.dumps(clean, sort_keys=True).encode()).hexdigest()[:12]
    return f"{kind}-{digest}"


def cached(
    trip_dir: Path | None,
    kind: str,
    params: dict,
    fetch: Callable[[], Any],
    fresh: bool = False,
) -> tuple[Any, bool]:
    """Return (data, was_cache_hit). Without a trip dir, always fetches."""
    if trip_dir is None:
        return fetch(), False
    path = trip_dir / "cache" / f"{cache_key(kind, params)}.json"
    if path.exists() and not fresh:
        return json.loads(path.read_text())["data"], True
    data = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in params.items() if k not in SECRET_PARAMS}
    path.write_text(
        json.dumps({"kind": kind, "params": clean, "fetched_at": time.time(), "data": data})
    )
    return data, False
