"""Tests for the settings file and for its effect on the linter. They use only the standard library."""

from __future__ import annotations

import unittest

from hoi4ci import config, lint
from hoi4ci.config import Config, ConfigError

from .modcase import BOM, ModCase


class KindTest(unittest.TestCase):
    def test_default_files(self) -> None:
        settings = Config()
        for path, kind in (
                ("common/ideas/a.txt", "script"),
                ("Common/Ideas/A.TXT", "script"),
                ("interface/a.gfx", "script"),
                ("interface/a.gui", "script"),
                ("gfx/entities/a.asset", "script"),
                ("localisation/english/a_l_english.yml", "text"),
                ("localisation/a.txt", None),
                ("common/a.yml", None),
                ("common/a", None),
                ("common/a.b/c", None),
                ("a.txt", None),
                ("tools/common/a.txt", None),
                ("interface/credits.txt", None),
                ("common/synchronized_dynamic_tokens/a.txt", None),
                ("map/buildings.txt", None),
                ("map/strategicregions/a.txt", "script"),
        ):
            with self.subTest(path=path):
                self.assertEqual(settings.kind(path), kind)

    def test_files_of_the_settings(self) -> None:
        settings = config.from_dict({"files": {
            "folders": ["Common", "localisation"],
            "script_types": [".txt"],
            "exclude": ["common/tables/", "common\\ideas\\old_*.txt", "COMMON/a.txt"],
        }})
        for path, kind in (
                ("common/b.txt", "script"),
                ("common/b.gfx", None),
                ("events/b.txt", None),
                ("common/a.txt", None),
                ("common/tables/b.txt", None),
                ("common/tables/more/b.txt", None),
                ("common/ideas/old_b.txt", None),
                ("common/ideas/new_b.txt", "script"),
                ("localisation/english/a_l_english.yml", "text"),
                ("interface/credits.txt", None),
        ):
            with self.subTest(path=path):
                self.assertEqual(settings.kind(path), kind)


class LoadTest(ModCase):
    def test_no_file_gives_the_default_values(self) -> None:
        self.assertEqual(config.load(self.root), Config())
        self.assertEqual((Config().line_end, Config().text_indent), ("\r\n", " "))

    def test_empty_file_gives_the_default_values(self) -> None:
        self.put("hoi4ci.toml", "# no settings\n")
        self.assertEqual(config.load(self.root), Config())

    def test_all_settings(self) -> None:
        self.put("hoi4ci.toml", """
[files]
folders = ["common", "events"]
script_types = ["txt"]
exclude = ["common/a.txt"]

[format]
line_end = "lf"
text_indent = 0

[lint.rules]
focus-unknown = "off"
text-key-twice = "warning"
namespace-other-file = "error"
""")
        settings = config.load(self.root)
        self.assertEqual(settings, Config(
            folders=("common", "events"), script_types=("txt",), exclude=("common/a.txt",), line_end="\n",
            text_indent="", rule_levels={"focus-unknown": "off", "text-key-twice": "warning",
                                         "namespace-other-file": "error"}))
        self.assertEqual([settings.level(rule) for rule in ("focus-unknown", "text-key-twice", "brace-open",
                                                            "namespace-other-file", "namespace-missing")],
                         ["off", "warning", "error", "error", "error"])

    def test_values_that_are_not_correct(self) -> None:
        for text, part in (
                ("[file]\n", "[file] is not a table of the settings"),
                ("files = 3\n", "files must be a table"),
                ("[files]\nfolder = []\n", "[files] folder is not a setting"),
                ('[files]\nfolders = "common"\n', "[files] folders must be a list of names"),
                ('[files]\nfolders = ["common/ideas"]\n', "[files] folders must be a list of names"),
                ("[files]\nscript_types = [1]\n", "[files] script_types must be a list of names"),
                ('[files]\nexclude = "common/a.txt"\n', "[files] exclude must be a list of paths"),
                ('[files]\nexclude = [""]\n', "[files] exclude must be a list of paths"),
                ('[format]\nline_end = "CRLF"\n', "[format] line_end must be"),
                ("[format]\ntext_indent = true\n", "[format] text_indent must be"),
                ("[format]\ntext_indent = -1\n", "[format] text_indent must be"),
                ("[format]\ntext_indent = 9\n", "[format] text_indent must be"),
                ('[format]\ntext_indent = "1"\n', "[format] text_indent must be"),
                ("[lint]\nrules = 3\n", "[lint.rules] must be a table"),
                ('[lint.rules]\nfocus-unknwon = "off"\n', "[lint.rules] focus-unknwon is not a rule"),
                ('[lint.rules]\nfocus-unknown = "no"\n', '[lint.rules] focus-unknown must be "error", "warning" or "off"'),
                ("[lint.rules]\nfocus-unknown = false\n", "[lint.rules] focus-unknown must be"),
                ("[lint]\noff = []\n", "[lint] off is not a setting"),
                ("[format\n", "The file is not valid TOML"),
                (b"[format]\nline_end = \"\xff\"\n", "The file is not valid TOML"),
        ):
            with self.subTest(text=text):
                self.put("hoi4ci.toml", text)
                with self.assertRaises(ConfigError) as caught:
                    config.load(self.root)
                self.assertIn(part, str(caught.exception))
                self.assertTrue(str(caught.exception).startswith("hoi4ci.toml: "))


class LintSettingsTest(ModCase):
    def put_two_defects(self) -> None:
        # One error (a text key with two definitions) and one warning (a focus that the mod does not define).
        self.put("localisation/english/a_l_english.yml", BOM + b'l_english:\n a: "b"\n a: "c"\n')
        self.put("common/national_focus/a.txt",
                 "focus_tree = {\n\tfocus = {\n\t\tid = one\n\t\tprerequisite = { focus = two }\n\t}\n}\n")

    def levels(self) -> list[tuple[str, str]]:
        linter = lint.Linter(self.root, config.load(self.root))
        linter.run()
        return [(finding.rule, finding.level) for finding in linter.findings]

    def test_default_levels(self) -> None:
        self.put_two_defects()
        self.assertEqual(self.levels(), [("focus-unknown", "warning"), ("text-key-twice", "error")])
        self.assertEqual(self.run_main()[0], 1)

    def test_rule_that_is_off(self) -> None:
        self.put_two_defects()
        self.put("hoi4ci.toml", '[lint.rules]\nfocus-unknown = "off"\ntext-key-twice = "off"\n')
        self.assertEqual(self.levels(), [])
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("0 error(s), 0 warning(s)", out)

    def test_error_that_is_a_warning(self) -> None:
        self.put_two_defects()
        self.put("hoi4ci.toml", '[lint.rules]\ntext-key-twice = "warning"\n')
        self.assertEqual(self.levels(), [("focus-unknown", "warning"), ("text-key-twice", "warning")])
        code, out, _ = self.run_main(github=True)
        self.assertEqual(code, 0)
        self.assertIn("0 error(s), 2 warning(s)", out)
        self.assertIn("::warning file=localisation/english/a_l_english.yml,line=3::", out)

    def test_warning_that_is_an_error(self) -> None:
        self.put_two_defects()
        self.put("hoi4ci.toml", '[lint.rules]\nfocus-unknown = "error"\ntext-key-twice = "off"\n')
        self.assertEqual(self.levels(), [("focus-unknown", "error")])
        self.assertEqual(self.run_main()[0], 1)

    def test_report_only_does_not_fail(self) -> None:
        self.put_two_defects()
        code, out, _ = self.run_main("--report-only")
        self.assertEqual(code, 0)
        self.assertIn("1 error(s), 1 warning(s)", out)
        self.assertIn("[text-key-twice]", out)

    def test_report_only_does_not_hide_an_error_of_the_run(self) -> None:
        self.put("hoi4ci.toml", "[lint.rules]\nno-such-rule = \"off\"\n")
        code, out, err = self.run_main("--report-only")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("error: hoi4ci.toml: [lint.rules] no-such-rule is not a rule", err)

    def test_folders_of_the_settings(self) -> None:
        self.put("hoi4ci.toml", '[files]\nfolders = ["common"]\nexclude = ["common/tables/"]\n')
        self.put("common/a.txt", "a = b\n")
        self.put("common/tables/a.txt", "}\n")
        self.put("events/a.txt", "}\n")
        self.assertEqual(self.rules(), [])
        self.assertIn("1 script file(s) and 0 text file(s) examined", self.run_main()[1])


if __name__ == "__main__":
    unittest.main()
