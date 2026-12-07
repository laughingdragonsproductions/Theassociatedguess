#!/usr/bin/env py -3
"""Pick the next TAG backlog story and write a pending approval file."""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from vault_lib.satire_vault_monitor import parse_frontmatter  # noqa: E402

# Reuse publish helpers from the site build without running a full build.
sys.path.insert(0, str(SCRIPTS))
import build_from_vault as build  # noqa: E402


def pending_path() -> Path:
    home = Path(os.environ.get("USERPROFILE") or os.environ.get("HOME") or ".")
    return home / ".openclaw" / "business" / "jarvis" / "state" / "pending-satire.json"


def dek_preview(path: Path, limit: int = 220) -> str:
    text = path.read_text(encoding="utf-8")
    body = build.extract_body(text)
    body = build.strip_workflow_lines(body)
    flat = re.sub(r"\s+", " ", body).strip()
    return flat[:limit] + ("…" if len(flat) > limit else "")


def main() -> None:
    src, queue = build.pick_next_publish_source()
    out = pending_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    if src is None:
        payload = {
            "ready": False,
            "reason": "no eligible backlog story",
            "queuedAt": datetime.now(UTC).isoformat(),
        }
        out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(payload))
        return

    meta = parse_frontmatter(src.read_text(encoding="utf-8"))
    slug = build.slug_from_path(src)
    payload = {
        "ready": True,
        "queuedAt": datetime.now(UTC).isoformat(),
        "vaultPath": str(src),
        "sourceQueue": queue,
        "title": build.extract_title(meta, build.extract_body(src.read_text(encoding="utf-8")), src),
        "slug": slug,
        "section": build.normalize_section(str(meta.get("section") or "News")),
        "dek": dek_preview(src),
        "approveCommand": f'scripts/satire-publish-approved.ps1 -VaultPath "{src}"',
    }
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()