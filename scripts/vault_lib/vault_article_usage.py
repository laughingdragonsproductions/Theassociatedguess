"""Backlog eligibility and vault hygiene without desktop-agent."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .satire_vault_monitor import parse_frontmatter

DATE_FOLDER_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _manifest_entries(vault: Path) -> list[dict[str, Any]]:
    manifest = vault / "articles" / "Stories-Used" / "manifest.json"
    if not manifest.is_file():
        return []
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _used_filenames(vault: Path) -> set[str]:
    used = vault / "articles" / "Stories-Used"
    names = {p.name.lower() for p in used.glob("*.md")} if used.is_dir() else set()
    for row in _manifest_entries(vault):
        filename = str(row.get("filename") or "").strip()
        if filename:
            names.add(filename.lower())
    return names


def owner_skip_story_reason(meta: dict[str, str], *, slug: str = "") -> str | None:
    for key in ("owner_skip", "skip_reason", "hold_reason"):
        if str(meta.get(key) or "").strip():
            return str(meta.get(key)).strip()
    status = str(meta.get("status") or "").strip().lower()
    if status in {"hold", "skip", "quarantine"}:
        return status
    if str(meta.get("skip") or "").strip().lower() in {"true", "yes", "1"}:
        return "skip flag"
    if slug and slug.lower().startswith("dont-"):
        return "filename"
    return None


def is_backlog_eligible(path: Path, vault: Path) -> bool:
    if path.name.lower() == "readme.md":
        return False
    if path.name.lower() in _used_filenames(vault):
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    meta = parse_frontmatter(text)
    if owner_skip_story_reason(meta, slug=path.stem):
        return False
    published = str(meta.get("published") or "").strip().lower()
    if published and published not in {"false", "no", "0", ""}:
        return False
    return True


def _duplicate_paths(vault: Path, keep: Path) -> list[Path]:
    articles = vault / "articles"
    if not articles.is_dir():
        return []
    target_name = keep.name.lower()
    target_stem = keep.stem.lower()
    found: list[Path] = []
    backlog = articles / "Backlog"
    if backlog.is_dir():
        for candidate in backlog.glob("*.md"):
            if candidate.resolve() == keep.resolve():
                continue
            if candidate.name.lower() == target_name or candidate.stem.lower() == target_stem:
                found.append(candidate)
    for child in articles.iterdir():
        if not child.is_dir() or not DATE_FOLDER_RE.match(child.name):
            continue
        for candidate in child.glob("*.md"):
            if candidate.resolve() == keep.resolve():
                continue
            if candidate.name.lower() == target_name or candidate.stem.lower() == target_stem:
                found.append(candidate)
    return found


def purge_vault_duplicates(dest: Path, *, vault: Path) -> dict[str, Any]:
    removed: list[str] = []
    for duplicate in _duplicate_paths(vault, dest):
        try:
            duplicate.unlink()
            removed.append(str(duplicate))
        except OSError:
            continue
    return {"removed": removed}