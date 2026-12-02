#!/usr/bin/env -S uv run --script
"""Contract tests for the babo install-script runner.

Every execution case writes throwaway scripts into a temporary directory and
runs the stowed copy from the repo with the current interpreter. Nothing is
executed against the real install-scripts directory.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import NamedTuple

try:  # script invocation (uv run tests/babo.py): tests/ is sys.path[0]
    from _just import JUSTFILE, recipe_block
except ImportError:  # module invocation (python -m unittest tests.babo)
    from tests._just import JUSTFILE, recipe_block

ROOT = Path(__file__).resolve().parent.parent
BABO = ROOT / "scripts/dot-local/scripts/babo"
README = ROOT / "README.md"
INSTALL = ROOT / "install"
ZPROFILE = ROOT / "zsh/dot-zprofile"


class Run(NamedTuple):
    returncode: int
    stdout: str
    stderr: str


class BaboTest(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.log = self.dir / "ran.log"

    def make_script(
        self, name: str, body: str = "", *, directory: Path | None = None
    ) -> Path:
        path = (directory or self.dir) / name
        path.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'printf "%s\\n" "$0" >> "$LOG"\n'
            f"{body}\n"
        )
        path.chmod(0o755)
        return path

    def make_file(
        self, name: str, body: str = "", *, directory: Path | None = None
    ) -> Path:
        path = (directory or self.dir) / name
        path.write_text(body)
        path.chmod(0o644)
        return path

    def run_babo(self, *args: str, env: dict[str, str | None] | None = None) -> Run:
        child_env = {**os.environ, "LOG": str(self.log)}
        for key, value in (env or {}).items():
            if value is None:
                child_env.pop(key, None)
            else:
                child_env[key] = value
        result = subprocess.run(
            [sys.executable, str(BABO), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            env=child_env,
        )
        return Run(result.returncode, result.stdout, result.stderr)

    def ran(self) -> list[str]:
        if not self.log.exists():
            return []
        return self.log.read_text().splitlines()

    def execute_lines(self, run: Run) -> list[str]:
        return [line for line in run.stdout.splitlines() if "execute:" in line]

    def filtered_lines(self, run: Run) -> list[str]:
        return [line for line in run.stdout.splitlines() if "filtered:" in line]

    def test_dry_run_does_not_execute(self) -> None:
        self.make_script("a.sh")
        run = self.run_babo("install", "--dry-run", "--target-dir", str(self.dir))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.ran(), [])
        self.assertEqual(len(self.execute_lines(run)), 1)
        self.assertIn("[DRY_RUN]: execute:", run.stdout)

    def test_executes_only_executable_regular_files(self) -> None:
        self.make_script("a.sh")
        self.make_file("b.sh")
        (self.dir / "subdir").mkdir()
        run = self.run_babo("install", "--target-dir", str(self.dir))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual([Path(line).name for line in self.ran()], ["a.sh"])
        self.assertEqual(len(self.execute_lines(run)), 1)

    def test_pick_selects_matching_stems(self) -> None:
        self.make_script("gopls.sh")
        self.make_script("ruff.sh")
        for pick in ("gopls", "^gopls$"):
            with self.subTest(pick=pick):
                run = self.run_babo(
                    "install", "--dry-run", "--target-dir", str(self.dir), pick
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(len(self.execute_lines(run)), 1)
                self.assertIn("gopls.sh", run.stdout)
                self.assertIn(f"filtered: {pick} -- ruff.sh", run.stdout)
                self.assertEqual(self.ran(), [])

    def test_pick_uses_python_regex_alternation(self) -> None:
        self.make_script("gopls.sh")
        self.make_script("ruff.sh")
        self.make_script("fd.sh")
        run = self.run_babo(
            "install", "--dry-run", "--target-dir", str(self.dir), "gopls|ruff"
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(self.execute_lines(run)), 2)
        self.assertIn("gopls.sh", run.stdout)
        self.assertIn("ruff.sh", run.stdout)
        self.assertIn("filtered: gopls|ruff -- fd.sh", run.stdout)
        self.assertEqual(self.ran(), [])

    def test_real_run_reports_filtered_scripts(self) -> None:
        self.make_script("gopls.sh")
        self.make_script("ruff.sh")
        run = self.run_babo("install", "--target-dir", str(self.dir), "gopls")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual([Path(line).name for line in self.ran()], ["gopls.sh"])
        self.assertIn("filtered: gopls -- ruff.sh", run.stdout)

    def test_pick_with_no_match_runs_nothing(self) -> None:
        self.make_script("gopls.sh")
        self.make_script("ruff.sh")
        run = self.run_babo(
            "install", "--dry-run", "--target-dir", str(self.dir), "zzz"
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.execute_lines(run), [])
        self.assertEqual(len(self.filtered_lines(run)), 2)
        self.assertEqual(self.ran(), [])

    def test_target_dir_from_environment(self) -> None:
        self.make_script("a.sh")
        run = self.run_babo(
            "install",
            "--dry-run",
            env={"BABO_TARGET_DIR": str(self.dir)},
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(self.execute_lines(run)), 1)

    def test_target_dir_flag_wins_over_environment(self) -> None:
        self.make_script("a.sh")
        run = self.run_babo(
            "install",
            "--dry-run",
            "--target-dir",
            str(self.dir),
            env={"BABO_TARGET_DIR": str(self.dir / "missing")},
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(self.execute_lines(run)), 1)

    def test_missing_target_dir_is_an_error(self) -> None:
        run = self.run_babo("install", "--dry-run", env={"BABO_TARGET_DIR": None})
        self.assertEqual(run.returncode, 2)
        self.assertIn("--target-dir", run.stderr)

    def test_nonexistent_target_dir_is_an_error(self) -> None:
        run = self.run_babo(
            "install", "--dry-run", "--target-dir", str(self.dir / "missing")
        )
        self.assertEqual(run.returncode, 2)
        self.assertIn("does not exist", run.stderr)
        self.assertIn("usage: babo install", run.stderr)

    def test_invalid_regex_is_an_error(self) -> None:
        self.make_script("a.sh")
        run = self.run_babo("install", "--dry-run", "--target-dir", str(self.dir), "[")
        self.assertEqual(run.returncode, 2)
        self.assertIn("invalid PICK regex", run.stderr)

    def test_failure_stops_the_run(self) -> None:
        self.make_script("a-fail.sh", "exit 3")
        self.make_script("b-after.sh")
        run = self.run_babo("install", "--target-dir", str(self.dir))
        self.assertEqual(run.returncode, 3)
        self.assertEqual([Path(line).name for line in self.ran()], ["a-fail.sh"])
        self.assertIn("exited 3", run.stderr)

    def test_signal_termination_reports_128_plus_signal(self) -> None:
        self.make_script("term.sh", "kill -TERM $$")
        run = self.run_babo("install", "--target-dir", str(self.dir))
        self.assertEqual(run.returncode, 143)
        self.assertIn("terminated by signal 15", run.stderr)

    def test_scripts_run_in_sorted_order(self) -> None:
        self.make_script("b.sh")
        self.make_script("a.sh")
        run = self.run_babo("install", "--target-dir", str(self.dir))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual([Path(line).name for line in self.ran()], ["a.sh", "b.sh"])

    def test_version_and_help(self) -> None:
        version = self.run_babo("--version")
        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertIn("0.2.0", version.stdout)

        for args in ((), ("--help",)):
            with self.subTest(args=args):
                help_run = self.run_babo(*args)
                self.assertEqual(help_run.returncode, 0, help_run.stderr)
                self.assertIn("install", help_run.stdout)

    def test_repo_script_is_executable(self) -> None:
        self.assertTrue(BABO.is_file())
        self.assertTrue(os.access(BABO, os.X_OK))
        self.assertIn("uv run --script", BABO.read_text().splitlines()[0])

    @unittest.skipUnless(shutil.which("uv"), "uv not installed")
    def test_shebang_execution(self) -> None:
        result = subprocess.run(
            [str(BABO), "--version"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0.2.0", result.stdout)


class MigrationTest(unittest.TestCase):
    """Keep the docs and packaging pointed at the in-repo runner."""

    STALE = (
        "github.com/bdatko/babo",
        "uv tool install git+https://github.com/bdatko/babo",
        "uv tool update-shell",
    )

    def test_no_external_babo_instructions(self) -> None:
        for path in (README, JUSTFILE, INSTALL, BABO):
            text = path.read_text()
            for stale in self.STALE:
                with self.subTest(path=path.name, stale=stale):
                    self.assertNotIn(stale, text)

    def test_readme_points_at_the_stowed_script(self) -> None:
        text = README.read_text()
        self.assertIn("scripts/dot-local/scripts/babo", text)
        self.assertIn("~/.local/scripts/babo", text)

    def test_uv_tool_bin_is_on_path(self) -> None:
        self.assertIn('addToPath "$HOME/.local/bin"', ZPROFILE.read_text())

    def test_package_recipes_use_the_repo_copy(self) -> None:
        for name in ("packages-check", "packages"):
            with self.subTest(name=name):
                self.assertIn("./scripts/dot-local/scripts/babo", recipe_block(name))


if __name__ == "__main__":
    unittest.main()
