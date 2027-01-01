"""Tests for the commands, the list of rules and the version. They use only the standard library."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import unittest

import hoi4ci
from hoi4ci import cli, format_files
from hoi4ci.rules import RULES

from .modcase import ModCase

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


class CommandTest(ModCase):
    def run_cli(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_lint_and_format(self) -> None:
        self.put("common/a.txt", "a = {\nb = c\n}\n")
        code, out, _ = self.run_cli("lint", "--root", self.root)
        self.assertEqual(code, 0)
        self.assertIn("1 script file(s) and 0 text file(s) examined", out)
        code, out, _ = self.run_cli("format", "--root", self.root)
        self.assertEqual(code, 1)
        self.assertIn("not formatted: common/a.txt", out)
        self.assertEqual(self.run_cli("format", "--root", self.root, "--write")[0], 0)
        self.assertEqual(self.get("common/a.txt"), b"a = {\r\n\tb = c\r\n}\r\n")

    def test_version_and_help(self) -> None:
        self.assertEqual(self.run_cli("--version"), (0, f"hoi4ci {hoi4ci.__version__}\n", ""))
        code, out, _ = self.run_cli("--help")
        self.assertEqual(code, 0)
        self.assertIn("python -m hoi4ci lint", out)

    def test_no_command_and_unknown_command(self) -> None:
        for args in ((), ("check",), ("--root", self.root)):
            with self.subTest(args=args):
                code, out, err = self.run_cli(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("python -m hoi4ci lint", err)

    def test_module_runs_from_a_different_folder(self) -> None:
        # The Action runs the module with PYTHONPATH from the folder of the mod.
        self.put("common/a.txt", "a = b\r\n")
        environment = dict(os.environ, PYTHONPATH=ROOT)
        environment.pop("GITHUB_ACTIONS", None)
        result = subprocess.run([sys.executable, "-m", "hoi4ci", "lint"], cwd=self.root, env=environment,
                                capture_output=True, text=True, check=False)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("1 script file(s) and 0 text file(s) examined: 0 error(s), 0 warning(s)", result.stdout)


class GitHubOutputTest(ModCase):
    def put_mod_in_a_folder(self) -> str:
        """Make a mod in the folder `mod` of the repository. Return the folder of the mod."""
        self.put("mod/descriptor.mod", 'name="Test"\nsupported_version="1.*"\n')
        self.put("mod/common/a.txt", "a = {\nb = c\n")
        self.put("mod/common/b.txt", "a = {\nb = c\n}\n")
        return os.path.join(self.root, "mod")

    def test_linter_gives_the_path_from_the_repository(self) -> None:
        root = self.put_mod_in_a_folder()
        code, out, _ = self.run_main(root=root, github=True, workspace=self.root)
        self.assertEqual(code, 1)
        self.assertIn("common/a.txt:1: error [brace-open]", out)
        self.assertIn("::error file=mod/common/a.txt,line=1::", out)

    def test_formatter_gives_the_path_from_the_repository(self) -> None:
        root = self.put_mod_in_a_folder()
        code, out, _ = self.run_main(tool=format_files, root=root, github=True, workspace=self.root)
        self.assertEqual(code, 1)
        self.assertIn("not formatted: common/b.txt", out)
        self.assertIn("::error file=mod/common/b.txt::The file is not formatted.", out)
        self.assertNotIn("file=mod/common/a.txt", out)

    def test_formatter_gives_no_message_on_a_file_that_it_formats(self) -> None:
        root = self.put_mod_in_a_folder()
        code, out, _ = self.run_main("--write", tool=format_files, root=root, github=True, workspace=self.root)
        self.assertEqual(code, 0)
        self.assertNotIn("::", out)

    def test_no_message_for_github_on_a_computer(self) -> None:
        root = self.put_mod_in_a_folder()
        self.assertNotIn("::", self.run_main(root=root)[1])
        self.assertNotIn("::", self.run_main(tool=format_files, root=root)[1])

    def test_file_that_is_not_in_the_repository(self) -> None:
        root = self.put_mod_in_a_folder()
        other = os.path.join(self.root, "other")
        os.mkdir(other)
        self.assertIn("::error file=common/a.txt,line=1::", self.run_main(root=root, github=True, workspace=other)[1])


class RuleListTest(unittest.TestCase):
    def test_each_rule_of_the_linter_is_in_the_list(self) -> None:
        used = re.findall(r'self\.report\(\s*[^,]+,\s*[^,]+,\s*"([a-z0-9\-]+)"', read("hoi4ci", "lint.py"))
        self.assertEqual(len(used), read("hoi4ci", "lint.py").count("self.report("))
        self.assertEqual(sorted(set(used)), sorted(RULES))

    def test_levels(self) -> None:
        self.assertEqual({rule.level for rule in RULES.values()}, {"error", "warning"})

    def test_document_agrees_with_the_list(self) -> None:
        document = read("docs", "rules.md")
        rows = re.findall(r"^\| `([a-z0-9\-]+)` \| (.+) \| (error|warning) \|$", document, re.MULTILINE)
        self.assertEqual(rows, [(name, rule.text, rule.level) for name, rule in RULES.items()])


class WorkflowTest(unittest.TestCase):
    def test_each_action_has_a_full_commit_hash_and_a_version(self) -> None:
        folder = os.path.join(ROOT, ".github", "workflows")
        lines = []
        for name in sorted(os.listdir(folder)):
            lines += [line.strip() for line in read(".github", "workflows", name).splitlines() if "uses:" in line]
        lines += [line.strip() for line in read("action.yml").splitlines() if "uses:" in line]
        self.assertGreater(len(lines), 5)
        for line in lines:
            with self.subTest(line=line):
                self.assertRegex(line, r"^(- )?uses: (\./|[\w.\-]+/[\w.\-]+@([0-9a-f]{40}|[0-9a-f]{64}) # v\d+\.\d+\.\d+)$")

    def test_example_in_the_readme_has_the_same_hash_as_the_workflow(self) -> None:
        pinned = set(re.findall(r"actions/checkout@\S+ # v\S+", read(".github", "workflows", "checks.yml")))
        self.assertEqual(len(pinned), 1)
        self.assertEqual(set(re.findall(r"actions/checkout@\S+ # v\S+", read("README.md"))), pinned)


class VersionTest(unittest.TestCase):
    def test_version_agrees_with_the_release_file(self) -> None:
        manifest = json.loads(read(".release-please-manifest.json"))
        self.assertEqual(hoi4ci.__version__, manifest.get(".", "0.0.0"))
        self.assertEqual(read("version.txt").strip(), hoi4ci.__version__)
        self.assertRegex(read("hoi4ci", "__init__.py"), r'__version__ = "\d+\.\d+\.\d+"  # x-release-please-version')

    def test_release_settings_name_the_version_file(self) -> None:
        settings = json.loads(read("release-please-config.json"))
        self.assertIn("hoi4ci/__init__.py", settings["packages"]["."]["extra-files"])


if __name__ == "__main__":
    unittest.main()
