"""Parse satire vault markdown without desktop-agent."""

from __future__ import annotations

import re
from typing import Any

ID_RE = re.compile(r"dr-(\d+)", re.IGNORECASE)


def _parse_scalar(token: str) -> Any:
    token = token.strip()
    if not token:
        return ""
    lower = token.lower()
    if lower in {"true", "yes", "on"}:
        return True
    if lower in {"false", "no", "off"}:
        return False
    if (token.startswith('"') and token.endswith('"')) or (token.startswith("'") and token.endswith("'")):
        return token[1:-1]
    return token


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.lstrip().startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    block = parts[1]
    meta: dict[str, str] = {}
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = _parse_scalar(value)
        meta[key] = str(value) if not isinstance(value, bool) else ("true" if value else "false")
    return meta