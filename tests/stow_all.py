#!/usr/bin/env -S uv run --script
"""Contract tests for stow-all.py.

Every case builds a throwaway stow directory in a temporary directory and
runs the script against it through a fake ``stow`` executable that records
its arguments and working directory. Nothing is stowed or unstowed for
real; the one case without --root runs the fake against this repository's
own manifest, which is read-only and without side effects.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import NamedTuple

try:  # script invocation (uv run tests/stow_all.py): tests/ is sys.path[0]
    from _just import recipe_block
except ImportError:  # module invocation (python -m unittest tests.stow_all)
    from tests._just import recipe_block

ROOT = Path(__file__).resolve().parent.parent
STOW_ALL = ROOT / "stow-all.py"
MANIFEST = ROOT / "stow-packages"


def manifest_names() -> list[str]:
    """Package names listed in the real manifest, comments dropped."""
    names: list[str] = []
    for raw in MANIFEST.read_text(encoding="utf-8").splitlines():
        name = raw.split("#", 1)[0].strip()
        if name:
            names.append(name)
    return names


class Run(NamedTuple):
    returncode: int
    stdout: str
    stderr: str


class StowAllTest(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.log = self.dir / "calls.log"
        fake_bin = self.dir / "bin"
        fake_bin.mkdir()
        fake = fake_bin / "stow"
        fake.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$(pwd) $*" >> "$CALLS"\n')
        fake.chmod(0o755)

    def make_root(self, manifest: str, *packages: str) -> Path:
        root = self.dir / "root"
        root.mkdir()
        (root / "stow-packages").write_text(manifest)
        for name in packages:
            (root / name).mkdir()
        # stow-all.py resolves --root, and on macOS that rewrites
        # /var/folders to /private/var/folders; compare like with like.
        return root.resolve()

    def run_all(
        self, *args: str, cwd: Path | None = None, path: str | None = None
    ) -> Run:
        if path is None:
            path = f"{self.dir / 'bin'}{os.pathsep}{os.environ['PATH']}"
        child_env = {**os.environ, "CALLS": str(self.log), "PATH": path}
        result = subprocess.run(
            [sys.executable, str(STOW_ALL), *args],
            cwd=str(cwd or self.dir),
            capture_output=True,
            text=True,
            check=False,
            env=child_env,
        )
        return Run(result.returncode, result.stdout, result.stderr)

    def calls(self) -> list[str]:
        if not self.log.exists():
            return []
        return self.log.read_text().splitlines()

    def test_restows_every_listed_package_in_order(self) -> None:
        root = self.make_root("# comment\nb\n\na\n", "a", "b")
        run = self.run_all("--root", str(root))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.calls(), [f"{root} -R --dotfiles b a"])

    def test_dry_run_appends_the_simulation_flag(self) -> None:
        root = self.make_root("a\n", "a")
        run = self.run_all("--root", str(root), "--dry-run")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.calls(), [f"{root} -R --dotfiles -n a"])

    def test_passthrough_flags_are_forwarded(self) -> None:
        root = self.make_root("a\n", "a")
        run = self.run_all("--root", str(root), "-n", "-v")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.calls(), [f"{root} -R --dotfiles -n -v a"])

    def test_relative_root_resolves_from_the_caller(self) -> None:
        root = self.make_root("a\n", "a")
        relative = os.path.relpath(root, self.dir.resolve())
        run = self.run_all("--root", relative)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.calls(), [f"{root} -R --dotfiles a"])

    def test_missing_manifest_is_an_error(self) -> None:
        root = self.dir / "empty"
        root.mkdir()
        run = self.run_all("--root", str(root))
        self.assertEqual(run.returncode, 1)
        self.assertIn("missing manifest", run.stderr)
        self.assertIn("stow-packages", run.stderr)
        self.assertEqual(self.calls(), [])

    def test_empty_manifest_is_an_error(self) -> None:
        root = self.make_root("# only a comment\n")
        run = self.run_all("--root", str(root))
        self.assertEqual(run.returncode, 1)
        self.assertIn("no packages listed", run.stderr)
        self.assertEqual(self.calls(), [])

    def test_missing_package_directory_is_an_error(self) -> None:
        root = self.make_root("a\nmissing\n", "a")
        run = self.run_all("--root", str(root))
        self.assertEqual(run.returncode, 1)
        self.assertIn("not package directories", run.stderr)
        self.assertIn("missing", run.stderr)
        self.assertEqual(self.calls(), [])

    def test_missing_stow_binary_is_an_error(self) -> None:
        root = self.make_root("a\n", "a")
        run = self.run_all("--root", str(root), path="")
        self.assertEqual(run.returncode, 127)
        self.assertIn("GNU Stow not found", run.stderr)
        self.assertEqual(self.calls(), [])

    def test_default_root_is_this_repository(self) -> None:
        # Doubles as a manifest-validity canary: a stow-packages entry
        # whose directory does not exist yet makes the script exit 1
        # here, mirroring `just stow-check`. That is the manifest's
        # problem, not this test's.
        run = self.run_all()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(self.calls()), 1)
        recorded = self.calls()[0]
        self.assertTrue(recorded.startswith(f"{ROOT} -R --dotfiles"), recorded)
        for name in manifest_names():
            self.assertIn(f" {name}", recorded)


class DocsTest(unittest.TestCase):
    """Keep the recipes pointed at the runner and its suites."""

    def test_stow_recipes_invoke_the_runner(self) -> None:
        for name in ("stow", "stow-check", "stow-args"):
            with self.subTest(name=name):
                self.assertIn("./stow-all.py", recipe_block(name))

    def test_verify_runs_the_new_suites(self) -> None:
        block = recipe_block("verify")
        for name in ("test-hygiene", "test-stow"):
            with self.subTest(name=name):
                self.assertIn(name, block)


if __name__ == "__main__":
    unittest.main()
