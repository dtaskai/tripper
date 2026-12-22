"""Local usage limits for every metered API, set below each free tier.

A call *reserves* its slot before the request is sent, under a file lock, so parallel
scout agents can never jointly overshoot. Failed requests keep their slot (conservative).
"""
from __future__ import annotations

import fcntl
import json
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path


class QuotaExceeded(RuntimeError):
    pass


@contextmanager
def _locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(".lock")
    with open(lock, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


class Quota:
    def __init__(self, path: Path, name: str, limit: int, warn_at: int | None = None,
                 period: str = "month", today: date | None = None):
        self.path = path
        self.name = name
        self.limit = limit
        self.warn_at = warn_at if warn_at is not None else int(limit * 0.8)
        d = today or date.today()
        self.period_key = d.strftime("%Y-%m") if period == "month" else d.isoformat()
        self.period = period

    # -- storage --
    def _all(self) -> dict:
        return json.loads(self.path.read_text()) if self.path.exists() else {}

    def _entry(self, data: dict) -> dict:
        e = data.get(self.name)
        if not e or e.get("period") != self.period_key:
            e = {"period": self.period_key, "count": 0}
        return e

    def used(self) -> int:
        return self._entry(self._all())["count"]

    def remaining(self) -> int:
        return max(self.limit - self.used(), 0)

    # -- operations --
    def reserve(self, n: int = 1) -> int:
        """Claim n calls or raise. Must be called BEFORE the request is sent."""
        with _locked(self.path):
            data = self._all()
            e = self._entry(data)
            if e["count"] + n > self.limit:
                raise QuotaExceeded(
                    f"{self.name}: local limit reached for {self.period_key} "
                    f"({e['count']}/{self.limit}, set below the free tier). "
                    "Use the next source in sources.md, or estimated values."
                )
            e["count"] += n
            data[self.name] = e
            self.path.write_text(json.dumps(data, indent=1))
        if e["count"] >= self.warn_at:
            print(f"WARNING: {self.name} usage {e['count']}/{self.limit} this {self.period}.", file=sys.stderr)
        return e["count"]

    def set_at_least(self, count: int) -> None:
        """Raise the local count to an externally observed value (never lowers it)."""
        with _locked(self.path):
            data = self._all()
            e = self._entry(data)
            e["count"] = max(e["count"], count)
            data[self.name] = e
            self.path.write_text(json.dumps(data, indent=1))

    def status(self) -> dict:
        return {"name": self.name, "period": self.period_key, "used": self.used(),
                "limit": self.limit, "warn_at": self.warn_at}


def for_api(name: str, today: date | None = None) -> Quota:
    """Limiter for a named API, configured in profile.yaml `limits:`."""
    from . import config

    cfg = config.profile()["limits"][name]
    return Quota(config.DATA / "usage.json", name, cfg["limit"], cfg.get("warn_at"),
                 cfg.get("per", "month"), today)


ALL_APIS = ("serpapi", "google_routes", "google_places", "open_meteo")
