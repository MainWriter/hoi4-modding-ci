"""Tests with the sample mods in tests/samples. They use only the standard library.

good-mod   A small mod with no findings. It uses the default settings.
unix-mod   A small mod with a settings file: Unix line ends, fewer folders, one rule off.
bad-mod    A small mod with defects. The workflow of this repository also uses it.
"""

from __future__ import annotations

import os
import unittest

from hoi4ci import config, format_files, lint

SAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")

BAD_FINDINGS = [
    ("common/national_focus/bad.txt", 15, "warning", "focus-unknown"),
    ("common/ideas/bad.txt", 1, "error", "brace-open"),
    ("common/ideas/bad.txt", 4, "error", "no-value"),
    ("common/national_focus/bad.txt", 3, "error", "focus-no-id"),
    ("common/national_focus/bad.txt", 14, "error", "focus-twice"),
    ("descriptor.mod", 1, "error", "descriptor-field"),
    ("events/bad.txt", 2, "error", "namespace-missing"),
    ("events/bad.txt", 7, "error", "event-twice"),
    ("events/bad.txt", 12, "error", "event-id-form"),
    ("localisation/english/bad_l_english.yml", 1, "error", "text-no-bom"),
    ("localisation/english/bad_l_english.yml", 3, "error", "text-key-twice"),
    ("localisation/english/bad_l_english.yml", 4, "error", "text-line-form"),
    ("localisation/english/bad_l_french.yml", 1, "error", "text-language"),
]


class SampleTest(unittest.TestCase):
    def check(self, name: str) -> tuple[tuple[int, int], list[tuple[str, int, str, str]], tuple]:
        root = os.path.join(SAMPLES, name)
        settings = config.load(root)
        linter = lint.Linter(root, settings)
        counts = linter.run()
        findings = [(finding.file, finding.line, finding.level, finding.rule) for finding in linter.findings]
        return counts, findings, format_files.run(root, False, settings)

    def test_good_mod(self) -> None:
        self.assertEqual(self.check("good-mod"), ((3, 1), [], (4, [], [], [])))

    def test_mod_with_a_settings_file(self) -> None:
        self.assertEqual(self.check("unix-mod"), ((1, 1), [], (2, [], [], [])))

    def test_mod_with_a_settings_file_needs_its_settings(self) -> None:
        root = os.path.join(SAMPLES, "unix-mod")
        linter = lint.Linter(root)
        linter.run()
        self.assertEqual({finding.rule for finding in linter.findings}, {"focus-unknown", "brace-close", "stray-text"})
        self.assertEqual(len(format_files.run(root, False)[1]), 2)

    def test_bad_mod(self) -> None:
        counts, findings, (total, changed, skipped, failed) = self.check("bad-mod")
        self.assertEqual(counts, (3, 2))
        self.assertEqual(findings, BAD_FINDINGS)
        self.assertEqual((total, len(changed), skipped, failed), (5, 4, ["common/ideas/bad.txt"], []))

    def test_sample_files_have_their_exact_bytes(self) -> None:
        # Git must not change the line ends of the samples. See .gitattributes.
        with open(os.path.join(SAMPLES, "good-mod", "events", "sample.txt"), "rb") as handle:
            data = handle.read()
        self.assertEqual(data.count(b"\r\n"), data.count(b"\n"))
        self.assertGreater(data.count(b"\r\n"), 5)
        with open(os.path.join(SAMPLES, "unix-mod", "common", "national_focus", "sample.txt"), "rb") as handle:
            self.assertNotIn(b"\r", handle.read())


if __name__ == "__main__":
    unittest.main()
