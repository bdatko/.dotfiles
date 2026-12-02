#!/usr/bin/env -S uv run --script
"""Contract tests for brew_install.awk.

Every case writes a history fixture into a temporary directory, runs the
generator there, and asserts the exact set of scripts it produced, the exit
status, and the user-facing lines on stderr. Nothing is written into the repo;
the ``just new-install-script`` cases are dry runs.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
GENERATOR = ROOT / "brew_install.awk"
INSTALL_SCRIPTS = ROOT / "install-scripts/dot-local/share/install-scripts"
JUSTFILE = ROOT / "justfile"
README = ROOT / "README.md"

HEADER = "#!/usr/bin/env bash\n\nset -euo pipefail\n\n"


def body(command: str) -> str:
    return f"{HEADER}{command}\n"


def recipe_block(name: str, text: str | None = None) -> str:
    """Return a justfile recipe's signature and body, without its doc comment."""
    lines = (JUSTFILE.read_text() if text is None else text).splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{name} "))
    for end in range(start + 1, len(lines)):
        line = lines[end]
        if line and not line[0].isspace():
            return "\n".join(lines[start:end])
    return "\n".join(lines[start:])


def recipe_doc(name: str, text: str | None = None) -> str:
    """Return the description just --list shows: the last comment above it."""
    lines = (JUSTFILE.read_text() if text is None else text).splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{name} "))
    for i in range(start - 1, -1, -1):
        if lines[i].startswith("#"):
            return lines[i].lstrip("#").strip()
        if not lines[i].startswith("["):
            break
    return ""


class Run(NamedTuple):
    returncode: int
    stdout: str
    stderr: str
    files: dict[str, str]


class GeneratorTest(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls) -> None:
        cls.awk = shutil.which("awk")
        if cls.awk is None:
            raise unittest.SkipTest("awk not on PATH")

    def run_awk(
        self,
        history: str,
        *,
        dry_run: str | None = "1",
        pick: str | None = None,
        seed: dict[str, str] | None = None,
    ) -> Run:
        with tempfile.TemporaryDirectory() as tmp:
            for name, content in (seed or {}).items():
                Path(tmp, name).write_text(content)
            fixture = Path(tmp, "history")
            fixture.write_text(history)
            command = [self.awk, "-f", str(GENERATOR)]
            if pick is not None:
                command += ["-v", f"pick={pick}"]
            if dry_run is not None:
                command += ["-v", f"dry_run={dry_run}"]
            result = subprocess.run(
                [*command, str(fixture)],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
                env={**os.environ, "LC_ALL": "C"},
            )
            files = {p.name: p.read_text() for p in Path(tmp).glob("*.sh")}
        return Run(result.returncode, result.stdout, result.stderr, files)

    def assert_run(
        self,
        history: str,
        *,
        files: dict[str, str],
        dry_run: str | None = "1",
        pick: str | None = None,
        seed: dict[str, str] | None = None,
        contains: tuple[str, ...] = (),
        absent: tuple[str, ...] = (),
    ) -> Run:
        run = self.run_awk(history, dry_run=dry_run, pick=pick, seed=seed)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, "")
        self.assertEqual(run.files, files)
        for needle in contains:
            self.assertIn(needle, run.stderr)
        for needle in absent:
            self.assertNotIn(needle, run.stderr)
        return run

    def test_writes(self) -> None:
        cases = (
            (
                "basic",
                "0 brew install fd\n",
                {"fd.sh": body("brew install fd")},
                ("found line: brew install fd", "writing install-script: fd.sh"),
            ),
            (
                "tap leaf",
                "0 brew install dmno-dev/tap/varlock\n",
                {"varlock.sh": body("brew install dmno-dev/tap/varlock")},
                (),
            ),
            (
                "cask at end",
                "0 brew install font-hack-nerd-font --cask\n",
                {
                    "font-hack-nerd-font.sh": body(
                        "brew install --cask font-hack-nerd-font"
                    )
                },
                (),
            ),
            (
                "one file per command",
                "0 brew install just\n0 brew install taplo\n",
                {
                    "just.sh": body("brew install just"),
                    "taplo.sh": body("brew install taplo"),
                },
                (),
            ),
            (
                "packages named like wrappers",
                "0 brew install sudo\n0 brew install env\n0 brew install command\n",
                {
                    "sudo.sh": body("brew install sudo"),
                    "env.sh": body("brew install env"),
                    "command.sh": body("brew install command"),
                },
                (),
            ),
        )
        for label, history, files, contains in cases:
            with self.subTest(label):
                self.assert_run(history, files=files, dry_run="0", contains=contains)

    def test_dry_run_is_the_default(self) -> None:
        history = "0 brew install zzz-demo\n"
        for label, dry_run in (("absent", None), ("empty", ""), ("one", "1")):
            with self.subTest(label):
                run = self.assert_run(history, files={}, dry_run=dry_run)
                self.assertIn(
                    "[DRY_RUN]: found line: brew install zzz-demo", run.stderr
                )
        run = self.assert_run(
            history,
            files={"zzz-demo.sh": body("brew install zzz-demo")},
            dry_run="0",
        )
        self.assertNotIn("[DRY_RUN]", run.stderr)

    def test_shebang_runs(self) -> None:
        cases = (
            ("dry", (), {}),
            (
                "write",
                ("-v", "dry_run=0"),
                {"zzz-demo.sh": body("brew install zzz-demo")},
            ),
        )
        for label, args, files in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                fixture = Path(tmp, "history")
                fixture.write_text("0 brew install zzz-demo\n")
                result = subprocess.run(
                    [str(GENERATOR), *args, str(fixture)],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    check=False,
                    env={**os.environ, "LC_ALL": "C"},
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                found = {p.name: p.read_text() for p in Path(tmp).glob("*.sh")}
                self.assertEqual(found, files)

    def test_dedupe(self) -> None:
        history = (
            "0 brew install fd\n"
            "0 brew install fd\n"
            "0 brew install fd \n"
            "0 brew install   fd\n"
            "0 sudo brew install fd\n"
            "0 HOMEBREW_X=1 brew install fd\n"
        )
        run = self.assert_run(
            history,
            files={"fd.sh": body("brew install fd")},
            dry_run="0",
            contains=("found line: brew install fd (x6)",),
        )
        self.assertEqual(run.stderr.count("writing install-script: fd.sh"), 1)
        self.assertNotIn("from:", run.stderr)

    def test_dedupe_reports_the_first_source_line(self) -> None:
        history = "0 sudo brew install fd\n0 brew install fd\n"
        run = self.assert_run(
            history,
            files={"fd.sh": body("brew install fd")},
            dry_run="0",
            contains=("found line: brew install fd (x2, from: sudo brew install fd)",),
        )
        self.assertEqual(run.stderr.count("writing install-script: fd.sh"), 1)

    def test_cask_spellings_are_one_command(self) -> None:
        history = "0 brew install foo --cask\n0 brew install --cask foo\n"
        self.assert_run(
            history,
            files={"foo.sh": body("brew install --cask foo")},
            dry_run="0",
            contains=("(x2)",),
            absent=("conflict",),
        )

    def test_report_order_is_first_seen(self) -> None:
        history = "0 brew install zeta\n0 brew install alpha\n0 brew install mike\n"
        run = self.assert_run(history, files={}, dry_run=None)
        found = [line for line in run.stderr.splitlines() if "found line:" in line]
        self.assertEqual(
            found,
            [
                "[DRY_RUN]: found line: brew install zeta",
                "[DRY_RUN]: found line: brew install alpha",
                "[DRY_RUN]: found line: brew install mike",
            ],
        )

    def test_conflict_two_commands(self) -> None:
        history = "0 brew install foopkg\n0 brew install --cask foopkg\n"
        self.assert_run(
            history,
            files={},
            dry_run="0",
            contains=(
                "conflict for foopkg.sh: brew install foopkg | brew install --cask foopkg",
                (
                    "conflict for foopkg.sh: nothing written; rerun with a REGEX"
                    " that matches only one of them"
                ),
            ),
        )

    def test_conflict_three_commands_is_one_report(self) -> None:
        history = (
            "0 brew install varlock\n"
            "0 brew install dmno-dev/tap/varlock\n"
            "0 brew install --cask varlock\n"
        )
        run = self.assert_run(
            history,
            files={},
            dry_run="0",
            contains=(
                (
                    "conflict for varlock.sh: brew install varlock"
                    " | brew install dmno-dev/tap/varlock"
                    " | brew install --cask varlock"
                ),
            ),
        )
        reports = [
            line
            for line in run.stderr.splitlines()
            if "conflict for varlock.sh: brew" in line
        ]
        self.assertEqual(len(reports), 1, run.stderr)

    def test_conflict_does_not_block_other_names(self) -> None:
        history = (
            "0 brew install foopkg\n0 brew install --cask foopkg\n0 brew install just\n"
        )
        self.assert_run(
            history,
            files={"just.sh": body("brew install just")},
            dry_run="0",
        )

    def test_conflict_leaves_existing_file_alone(self) -> None:
        original = body("# hand-maintained\nbrew install varlock")
        history = "0 brew install varlock\n0 brew install --cask varlock\n"
        self.assert_run(
            history,
            files={"varlock.sh": original},
            dry_run="0",
            seed={"varlock.sh": original},
            contains=("conflict for varlock.sh:",),
        )

    def test_rejects_noise(self) -> None:
        lines = (
            "history | grep brew install | tail",
            "home brew install git-credential-oauth",
            "env -u FOO brew install wget",
            "sudo -E brew install htop",
            "FOO=1 echo brew install fd",
        )
        for line in lines:
            with self.subTest(line):
                self.assert_run(
                    f"0 {line}\n",
                    files={},
                    dry_run="0",
                    contains=(f"skip not an install: {line}",),
                    absent=("found line:", "writing install-script:"),
                )

    def test_rejects_chained_sudo(self) -> None:
        lines = (
            "sudo brew install ripgrep && sudo brew install tree",
            "brew install ripgrep && sudo brew install tree",
            "brew install ripgrep; sudo brew install tree",
        )
        for line in lines:
            with self.subTest(line):
                self.assert_run(
                    f"0 {line}\n",
                    files={},
                    dry_run="0",
                    contains=(f"skip sudo in command: {line}",),
                    absent=("writing install-script:",),
                )

    def test_chained_install_without_wrapper_is_kept(self) -> None:
        line = "brew install ripgrep && brew install tree"
        self.assert_run(f"0 {line}\n", files={"tree.sh": body(line)}, dry_run="0")

    def test_strips_leading_wrappers(self) -> None:
        cases = (
            ("sudo", "sudo brew install fd"),
            ("command", "command brew install fd"),
            ("env", "env brew install fd"),
            ("assignment", "HOMEBREW_NO_AUTO_UPDATE=1 brew install fd"),
            ("combined", "sudo env FOO=1 command brew install fd"),
        )
        for label, line in cases:
            with self.subTest(label):
                self.assert_run(
                    f"0 {line}\n",
                    files={"fd.sh": body("brew install fd")},
                    dry_run="0",
                    contains=(f"found line: brew install fd (from: {line})",),
                )

    def test_wrapper_named_package_survives(self) -> None:
        self.assert_run(
            "0 sudo brew install sudo\n",
            files={"sudo.sh": body("brew install sudo")},
            dry_run="0",
        )

    def test_pick_filters(self) -> None:
        history = "0 brew install fd\n0 brew install just\n"
        self.assert_run(
            history,
            files={"fd.sh": body("brew install fd")},
            dry_run="0",
            pick="fd",
            absent=("just.sh",),
        )
        self.assert_run(
            history,
            files={"fd.sh": body("brew install fd")},
            dry_run="0",
            pick="^brew install fd$",
            absent=("just.sh",),
        )

    def test_pick_zero_or_empty_is_all(self) -> None:
        history = "0 brew install fd\n0 brew install just\n"
        expected = {
            "fd.sh": body("brew install fd"),
            "just.sh": body("brew install just"),
        }
        for pick in ("0", ""):
            with self.subTest(pick):
                self.assert_run(history, files=expected, dry_run="0", pick=pick)

    def test_pick_without_match_is_silent(self) -> None:
        run = self.assert_run("0 brew install fd\n", files={}, dry_run="0", pick="zzz")
        self.assertEqual(run.stderr, "")

    def test_pick_sees_wrappers(self) -> None:
        run = self.assert_run(
            "0 sudo brew install fd\n",
            files={"fd.sh": body("brew install fd")},
            dry_run="0",
            pick="^sudo",
        )
        self.assertIn(
            "found line: brew install fd (from: sudo brew install fd)", run.stderr
        )

    def test_pick_bare_anchor_skips_wrapped_line(self) -> None:
        run = self.assert_run(
            "0 sudo brew install fd\n", files={}, dry_run="0", pick="^brew install"
        )
        self.assertEqual(run.stderr, "")

    def test_hand_maintained_is_left_alone(self) -> None:
        seeded = {
            "commented.sh": body("# mine\nbrew install commented --verbose"),
            "two-commands.sh": body("brew install tree\nbrew install two-commands"),
        }
        history = "0 brew install commented\n0 brew install two-commands\n"
        self.assert_run(
            history,
            files=seeded,
            dry_run="0",
            seed=seeded,
            contains=(
                "skip hand-maintained: commented.sh",
                "skip hand-maintained: two-commands.sh",
            ),
            absent=("writing install-script:",),
        )

    def test_identical_generated_file_is_rewritten(self) -> None:
        existing = body("brew install fd")
        self.assert_run(
            "0 brew install fd\n",
            files={"fd.sh": existing},
            dry_run="0",
            seed={"fd.sh": existing},
            contains=("writing install-script: fd.sh",),
        )

    def test_header_only_file_is_generated(self) -> None:
        existing = HEADER
        self.assert_run(
            "0 brew install fd\n",
            files={"fd.sh": body("brew install fd")},
            dry_run="0",
            seed={"fd.sh": existing},
        )


class DocsTest(unittest.TestCase):
    """Keep the recipe and README pointing at the awk header, the one spec."""

    def test_recipe_passes_exactly_the_documented_options(self) -> None:
        header = GENERATOR.read_text().split("function ", 1)[0]
        documented = set(re.findall(r"^#\s+-v (\w+)=", header, re.MULTILINE))
        passed = set(re.findall(r"-v (\w+)=", recipe_block("new-install-script")))
        self.assertEqual(documented, {"pick", "dry_run"})
        self.assertEqual(passed, documented)

    def test_no_stale_regex_claim(self) -> None:
        for path in (GENERATOR, JUSTFILE, README):
            with self.subTest(path.name):
                self.assertNotIn("whole command line", path.read_text())

    def test_recipe_description_points_at_the_header(self) -> None:
        self.assertIn("brew_install.awk", recipe_doc("new-install-script"))

    def test_recipe_doc_requires_adjacency(self) -> None:
        text = "# docs\n\n[group('x')]\ndemo x:\n    @true\n"
        self.assertEqual(recipe_doc("demo", text), "")

    def test_recipe_block_stops_at_the_next_top_level_line(self) -> None:
        text = "demo x:\n    @true\n\n# next\ndemo2 y:\n    @false\n"
        block = recipe_block("demo", text)
        self.assertIn("@true", block)
        self.assertNotIn("# next", block)
        self.assertNotIn("demo2", block)

    def test_readme_points_at_the_header(self) -> None:
        self.assertIn("usage header in `brew_install.awk`", README.read_text())

    @unittest.skipUnless(shutil.which("just"), "just not installed")
    def test_list_shows_the_pointer(self) -> None:
        result = subprocess.run(
            [shutil.which("just") or "just", "--list"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "NO_COLOR": "1"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        line = next(
            line
            for line in result.stdout.splitlines()
            if line.strip().startswith("new-install-script")
        )
        self.assertIn("brew_install.awk", line)
        self.assertNotIn("whole command line", line)


@unittest.skipUnless(shutil.which("just"), "just not installed")
class JustRecipeTest(unittest.TestCase):
    maxDiff = None

    FIXTURE = (
        ": 1773101054:0;home brew install git-credential-oauth\n"
        ": 1773101058:0;brew install git-credential-oauth\n"
        ": 1773101060:0;sudo brew install zzz-demo\n"
        ": 1773101061:0;brew install dmno-dev/tap/varlock\n"
    )

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.history = Path(tmp.name, "history")
        self.history.write_text(self.FIXTURE)

    def run_recipe(self, pick: str) -> subprocess.CompletedProcess[str]:
        before = sorted(p.name for p in INSTALL_SCRIPTS.glob("*.sh"))
        result = subprocess.run(
            [shutil.which("just") or "just", "new-install-script", pick],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "HISTORY": str(self.history), "LC_ALL": "C"},
        )
        after = sorted(p.name for p in INSTALL_SCRIPTS.glob("*.sh"))
        self.assertEqual(before, after, "the default must be a dry run")
        return result

    def found(self, result: subprocess.CompletedProcess[str]) -> list[str]:
        return [line for line in result.stderr.splitlines() if "found line:" in line]

    def test_dry_run_by_default(self) -> None:
        result = self.run_recipe("zzz-demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.found(result),
            [
                "[DRY_RUN]: found line: brew install zzz-demo (from: sudo brew install zzz-demo)"
            ],
        )

    def test_zsh_history_is_normalized(self) -> None:
        result = self.run_recipe("^brew install git-credential-oauth$")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.found(result),
            ["[DRY_RUN]: found line: brew install git-credential-oauth"],
        )

    def test_pick_matches_a_wrapper_through_the_recipe(self) -> None:
        result = self.run_recipe("^sudo brew install zzz-demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.found(result),
            [
                (
                    "[DRY_RUN]: found line: brew install zzz-demo"
                    " (from: sudo brew install zzz-demo)"
                )
            ],
        )

    def test_regex_quoting(self) -> None:
        cases = (
            ("git-credential-oauth|zzz-demo", 2),
            ("tap/", 1),
            ("^sudo brew install zzz", 1),
        )
        for pick, expected in cases:
            with self.subTest(pick):
                result = self.run_recipe(pick)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(self.found(result)), expected, result.stderr)


if __name__ == "__main__":
    unittest.main()
