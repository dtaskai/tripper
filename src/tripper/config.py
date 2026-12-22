"""Paths, env and profile loading."""
from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
TRIPS = ROOT / "trips"
DATA = ROOT / "data"

load_dotenv(ROOT / ".env")


class MissingKey(RuntimeError):
    pass


def env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise MissingKey(
            f"{name} is not set. Add it to {ROOT / '.env'} (see .env.example)."
        )
    return val


def profile() -> dict:
    """Your profile.yaml (gitignored); on a fresh clone, profile.example.yaml."""
    path = ROOT / "profile.yaml"
    if not path.exists():
        path = ROOT / "profile.example.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


def trip_dir(slug: str | None) -> Path | None:
    if not slug:
        return None
    d = TRIPS / slug
    (d / "cache").mkdir(parents=True, exist_ok=True)
    return d
