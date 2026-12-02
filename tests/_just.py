"""Shared justfile parsing helpers for the contract tests."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JUSTFILE = ROOT / "justfile"


def _start(name: str, lines: list[str]) -> int:
    return next(
        i
        for i, line in enumerate(lines)
        if line == f"{name}:" or line.startswith(f"{name} ")
    )


def recipe_block(name: str, text: str | None = None) -> str:
    """Return a justfile recipe's signature and body, without its doc comment."""
    lines = (JUSTFILE.read_text() if text is None else text).splitlines()
    start = _start(name, lines)
    for end in range(start + 1, len(lines)):
        line = lines[end]
        if line and not line[0].isspace():
            return "\n".join(lines[start:end])
    return "\n".join(lines[start:])


def recipe_doc(name: str, text: str | None = None) -> str:
    """Return the description just --list shows: the last comment above it."""
    lines = (JUSTFILE.read_text() if text is None else text).splitlines()
    start = _start(name, lines)
    for i in range(start - 1, -1, -1):
        if lines[i].startswith("#"):
            return lines[i].lstrip("#").strip()
        if not lines[i].startswith("["):
            break
    return ""
