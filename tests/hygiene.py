#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Guard the ``*.local`` convention that keeps machine-local files untracked.

Every check is an invariant of the naming convention, not of file content:

== hygiene/tracked-local ==     no ``*.local`` component is in the index
== hygiene/gitignore-pattern == the ``*.local`` ignore rule still exists
== hygiene/ignore-probe ==     git actually ignores a fresh ``*.local`` path
== hygiene/hook-exec-bit ==    githooks/pre-commit is tracked as executable
== hygiene/hook-wiring ==       git runs hooks from githooks/ (WARN before
                               wiring; never a FAIL, so a pre-bootstrap
                               clone still passes)

The failure modes this guards against -- a forced ``git add -f`` and a
broken ignore rule -- produce no git error at all; they only surface in a
public push. This suite runs in ``just verify`` and from
``githooks/pre-commit``, so the failure lands at commit time, before
anything leaves the machine.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GITIGNORE = ROOT / ".gitignore"
PROBE = "hygiene-probe.local"
HOOK = "githooks/pre-commit"

failures: list[str] = []


def emit(name: str, ok: bool, detail: str = "") -> bool:
    suffix = f" ({detail})" if detail else ""
    print(f"== hygiene/{name} == {'PASS' if ok else 'FAIL'}{suffix}")
    if not ok:
        failures.append(name)
    return ok


def warn(name: str, detail: str = "") -> None:
    suffix = f" ({detail})" if detail else ""
    print(f"== hygiene/{name} == WARN{suffix}")


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=False, cwd=ROOT
    )


def check_tracked_local() -> None:
    tracked = [line for line in git("ls-files").stdout.splitlines() if line]
    owners: dict[str, bool] = {}
    for path in tracked:
        parts = path.split("/")
        for i, part in enumerate(parts):
            if part.endswith(".local"):
                # A *.local name ignores everything beneath it, so a
                # forced add of a directory must fail like a forced add
                # of a file; flag the owning component, not each file.
                owner = "/".join(parts[: i + 1])
                owners[owner] = i == len(parts) - 1
                break
    emit(
        "tracked-local",
        not owners,
        f"{len(tracked)} paths" if not owners else f"{len(owners)} tracked",
    )
    for owner, is_file in sorted(owners.items()):
        recurse = "" if is_file else " -r"
        print(f"   tracked: {owner}  (git rm{recurse} --cached -- {owner})")


def check_gitignore_pattern() -> None:
    lines = (
        GITIGNORE.read_text(encoding="utf-8").splitlines() if GITIGNORE.exists() else []
    )
    emit("gitignore-pattern", any(line.strip() == "*.local" for line in lines))


def check_ignore_probe() -> None:
    ok = git("check-ignore", "--quiet", PROBE).returncode == 0
    emit(
        "ignore-probe",
        ok,
        "git ignores a fresh *.local path" if ok else f"{PROBE} is not ignored",
    )


def check_hook_exec_bit() -> None:
    fields = git("ls-files", "-s", "--", HOOK).stdout.split()
    mode = fields[0] if fields else ""
    emit("hook-exec-bit", mode == "100755", mode or "untracked")


def check_hook_wiring() -> None:
    configured = git("config", "--local", "core.hooksPath").stdout.strip()
    if not configured:
        warn("hook-wiring", "core.hooksPath is unset; run: just hooks")
        return
    configured_path = Path(configured)
    if not configured_path.is_absolute():
        configured_path = ROOT / configured_path
    if configured_path.resolve() == (ROOT / "githooks").resolve():
        emit("hook-wiring", True, configured)
    else:
        warn("hook-wiring", f"core.hooksPath is {configured}, not githooks/")


def main() -> int:
    check_tracked_local()
    check_gitignore_pattern()
    check_ignore_probe()
    check_hook_exec_bit()
    check_hook_wiring()
    if failures:
        print(f"hygiene: {', '.join(failures)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
