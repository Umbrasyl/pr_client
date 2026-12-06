"""Where the client finds the API: arguments, then environment, then the config file.

- ``PR_API_URL`` / ``PR_API_KEY`` environment variables, or
- ``~/.config/prime_radiant/config.toml``::

      url = "http://127.0.0.1:8080"
      key = "pr_..."

Keep that file private (``chmod 600``); never commit a key.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_PATH = Path(os.environ.get("PR_CONFIG", Path.home() / ".config" / "prime_radiant" / "config.toml"))
DEFAULT_URL = "http://127.0.0.1:8080"


@dataclass(frozen=True)
class Settings:
    url: str
    key: str | None

    def __repr__(self) -> str:  # never print the key
        shown = f"{self.key[:10]}…" if self.key else None
        return f"Settings(url={self.url!r}, key={shown!r})"


def load(url: str | None = None, key: str | None = None) -> Settings:
    file: dict = {}
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open("rb") as f:
            file = tomllib.load(f)
    return Settings(
        url=(url or os.environ.get("PR_API_URL") or file.get("url") or DEFAULT_URL).rstrip("/"),
        key=key or os.environ.get("PR_API_KEY") or file.get("key"),
    )
