"""A test case that makes a mod in a temporary folder."""

from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

from hoi4ci import config, lint


BOM = b"\xef\xbb\xbf"
DESCRIPTOR = b'name="Test"\nsupported_version="1.*"\n'


class ModCase(unittest.TestCase):
    """Makes a mod in a temporary folder."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        self.put("descriptor.mod", DESCRIPTOR)

    def put(self, path: str, data: bytes | str) -> None:
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data if isinstance(data, bytes) else data.encode("utf-8"))

    def get(self, path: str) -> bytes:
        with open(os.path.join(self.root, path), "rb") as handle:
            return handle.read()

    def findings(self) -> list[tuple[str, int, str]]:
        """Run the linter. Return the file, the line and the rule of each finding."""
        linter = lint.Linter(self.root, config.load(self.root))
        linter.run()
        return [(finding.file, finding.line, finding.rule) for finding in linter.findings]

    def rules(self) -> list[str]:
        return [rule for _, _, rule in self.findings()]

    def snapshot(self) -> dict[str, bytes]:
        """Return the contents of all files in the folder."""
        result = {}
        for folder, _, names in os.walk(self.root):
            for name in names:
                path = os.path.join(folder, name)
                with open(path, "rb") as handle:
                    result[os.path.relpath(path, self.root)] = handle.read()
        return result

    def run_main(self, *args: str, tool=lint, root: str | None = None, github: bool = False,
                 workspace: str | None = None) -> tuple[int, str, str]:
        """Run the main function of a tool. Return the exit code and the two outputs.

        `github` runs the tool as GitHub does. `workspace` is then the folder of the repository.
        """
        out, err = io.StringIO(), io.StringIO()
        environment = dict(os.environ)
        environment.pop("GITHUB_ACTIONS", None)
        environment.pop("GITHUB_WORKSPACE", None)
        if github:
            environment["GITHUB_ACTIONS"] = "true"
        if workspace:
            environment["GITHUB_WORKSPACE"] = workspace
        with mock.patch.dict(os.environ, environment, clear=True), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = tool.main(["--root", root or self.root, *args])
        self.assertNotIn("Traceback", err.getvalue())
        return code, out.getvalue(), err.getvalue()
