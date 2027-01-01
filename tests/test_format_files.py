"""Tests for the formatter. They use only the standard library."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from hoi4ci import format_files
from hoi4ci.config import Config

from .modcase import BOM, DESCRIPTOR, ModCase

UNIX = Config(line_end="\n", text_indent="")


class FormatTest(ModCase):
    def test_script_indent(self) -> None:
        before = 'a = {\r\nb = { c = "}" }   \n      d = {\n# }\n}\n\t}\n\n\n'
        after = 'a = {\r\n\tb = { c = "}" }\r\n\td = {\r\n\t\t# }\r\n\t}\r\n}\r\n'
        self.assertEqual(format_files.format_script(before), after)
        self.assertEqual(format_files.format_script(after), after)

    def test_script_that_is_not_safe(self) -> None:
        self.assertIsNone(format_files.format_script("a = {\n"))
        self.assertIsNone(format_files.format_script('a = "b\n'))

    def test_closing_brace_with_no_opening_brace(self) -> None:
        self.assertIsNone(format_files.format_script("a = {\n}\n}\nb = {\nc = 1\n}\n"))
        self.assertIsNone(format_files.format_script("a = {\n} } a = { b = {\n}\n}\n"))
        self.assertIsNone(format_files.format_script("}\na = {\n"))

    def test_quotation_marks_and_comments(self) -> None:
        for line in ('a = b # an odd " in a comment', 'a = "#" # }', 'a = "}" # it\'s "x'):
            with self.subTest(line=line):
                self.assertEqual(format_files.format_script(f"x = {{\n{line}\n}}\n"), f"x = {{\r\n\t{line}\r\n}}\r\n")

    def test_empty_files(self) -> None:
        # A script file with no text stays as it is. A mod uses such files to replace files of the game.
        for data in ("", "\n", "\xef\xbb\xbf \r\n\n"):
            with self.subTest(data=data):
                self.assertEqual(format_files.format_script(data), data)
        self.assertEqual(format_files.format_text(""), "\xef\xbb\xbf")

    def test_line_ends_and_spaces_in_names(self) -> None:
        self.assertEqual(format_files.format_script("a = b\r\r\nc = d"), "a = b\r\nc = d\r\n")
        self.assertEqual(format_files.format_script("a = b\xa0\n"), "a = b\xa0\r\n")

    def test_language_line_with_comment(self) -> None:
        self.assertEqual(format_files.format_text("  l_english: # note\n"), "\xef\xbb\xbfl_english: # note\r\n")

    def test_files_that_are_not_mod_files(self) -> None:
        workflow = b"jobs:\n  build:\n    name: \"Build\"\n"
        self.put(".github/workflows/a.yml", workflow)
        self.put("tools/notes.txt", b"list:\n    - item\n")
        self.put("README.txt", b"list:\n    - item\n")
        self.put("gfx/a.yml", workflow)
        self.put("map/buildings.txt", b"1;arms_factory;2914.00;9.50;1693.00;-1.57;0  \n")
        self.assertEqual(format_files.run(self.root, write=True), (0, [], [], []))
        self.assertEqual(self.get(".github/workflows/a.yml"), workflow)

    def test_not_utf8_does_not_stop_the_run(self) -> None:
        self.put("common/a.txt", b"a = {\nb = \"\xe9\xff\"\n}\n")
        format_files.run(self.root, write=True)
        self.assertEqual(self.get("common/a.txt"), b"a = {\r\n\tb = \"\xe9\xff\"\r\n}\r\n")

    def test_failed_file_is_not_written(self) -> None:
        self.put("common/a.txt", "a = {\nb = c\n}\n")
        self.put("common/b.txt", "d = {\ne = f\n}\n")
        original = format_files.fingerprint
        self.addCleanup(setattr, format_files, "fingerprint", original)
        format_files.fingerprint = lambda data: data if "a = {" in data else original(data)
        total, changed, skipped, failed = format_files.run(self.root, write=True)
        self.assertEqual((changed, failed), (["common/b.txt"], ["common/a.txt"]))
        self.assertEqual(self.get("common/a.txt"), b"a = {\nb = c\n}\n")
        self.assertEqual(self.run_main(tool=format_files)[0], 2)

    def test_text_in_quotation_marks_before_a_closing_brace(self) -> None:
        before = 'a = {\nnames = {\n"Alpha" "Zulu"\n"Zulu"}\n"x" } b = {\n}\n'
        after = 'a = {\r\n\tnames = {\r\n\t\t"Alpha" "Zulu"\r\n\t\t"Zulu"}\r\n\t"x" } b = {\r\n}\r\n'
        self.assertEqual(format_files.format_script(before), after)

    def test_letters_that_contain_a_space_byte(self) -> None:
        # "A with a ring" is C3 85 and "a with a grave" is C3 A0. Unicode sees 85 and A0 as a space.
        self.assertEqual(format_files.format_script("a = {\n  \xc3\xa0 = \xc3\x85  \n}\n"),
                         "a = {\r\n\t\xc3\xa0 = \xc3\x85\r\n}\r\n")
        self.assertEqual(format_files.format_text('l_english:\n\xc3\x85: "\xc3\x85"\n k: "x" #\xc3\x85  \n'),
                         '\xef\xbb\xbfl_english:\r\n \xc3\x85: "\xc3\x85"\r\n k: "x" #\xc3\x85\r\n')

    def test_text_file_that_is_not_utf8_gets_no_byte_order_mark(self) -> None:
        self.assertIsNone(format_files.format_text('l_english:\n a: "\xe9"\n'))
        data = b'l_english:\na: "caf\xe9"\n'
        self.put("localisation/english/a_l_english.yml", data)
        self.put("common/a.txt", "a = b\r\n")
        self.assertEqual(format_files.run(self.root, write=True)[1:], ([], ["localisation/english/a_l_english.yml"], []))
        self.assertEqual(self.get("localisation/english/a_l_english.yml"), data)
        self.assertIn("not valid UTF-8", self.run_main(tool=format_files)[1])

    def test_folder_that_does_not_exist_and_folder_with_no_files(self) -> None:
        self.assertEqual(self.run_main(tool=format_files, root=os.path.join(self.root, "no-such-folder"))[0], 2)
        self.put("tools/a.txt", "a = b\n")
        code, _, err = self.run_main(tool=format_files)
        self.assertEqual(code, 2)
        self.assertIn("found no script files", err)

    def test_failed_write_keeps_the_file(self) -> None:
        self.put("common/a.txt", "a = {\nb = c\n}\n")
        with mock.patch.object(os, "replace", side_effect=PermissionError(13, "Access is denied", "a.txt")):
            code, _, err = self.run_main("--write", tool=format_files)
        self.assertEqual(code, 2)
        self.assertEqual(self.snapshot(), {"descriptor.mod": DESCRIPTOR, os.path.join("common", "a.txt"): b"a = {\nb = c\n}\n"})

    def test_text_file(self) -> None:
        before = '  l_english:\na: "b"  \n   # note\n\tc:0 "d"'
        after = '\xef\xbb\xbfl_english:\r\n a: "b"\r\n   # note\r\n c:0 "d"\r\n'
        self.assertEqual(format_files.format_text(before), after)
        self.assertEqual(format_files.format_text(after), after)

    def test_run(self) -> None:
        self.put("common/a.txt", "a = {\nb = c\n}\n")
        self.put("common/bad.txt", "a = {\n")
        self.put("localisation/english/a_l_english.yml", 'l_english:\na: "\u00e9"\n')
        total, changed, skipped, failed = format_files.run(self.root, write=False)
        self.assertEqual((total, len(changed), skipped, failed), (3, 2, ["common/bad.txt"], []))
        self.assertEqual(self.get("common/a.txt"), b"a = {\nb = c\n}\n")

        format_files.run(self.root, write=True)
        self.assertEqual(self.get("common/a.txt"), b"a = {\r\n\tb = c\r\n}\r\n")
        self.assertEqual(self.get("localisation/english/a_l_english.yml"),
                         BOM + 'l_english:\r\n a: "\u00e9"\r\n'.encode("utf-8"))
        self.assertEqual(self.get("common/bad.txt"), b"a = {\n")
        self.assertEqual(format_files.run(self.root, write=False)[1], [])


class SettingsTest(ModCase):
    def test_unix_line_ends_and_no_space_before_a_key(self) -> None:
        self.assertEqual(format_files.format_script("a = {\r\nb = c\r\n}\r\n", UNIX), "a = {\n\tb = c\n}\n")
        before = '  l_english:\r\n a: "b"  \r\n   # note\r\n\tc:0 "d"'
        after = '\xef\xbb\xbfl_english:\na: "b"\n   # note\nc:0 "d"\n'
        self.assertEqual(format_files.format_text(before, UNIX), after)
        self.assertEqual(format_files.format_text(after, UNIX), after)

    def test_number_of_spaces_before_a_key(self) -> None:
        self.assertEqual(format_files.format_text('l_english:\na: "b"\n', Config(text_indent="  ")),
                         '\xef\xbb\xbfl_english:\r\n  a: "b"\r\n')

    def test_the_run_uses_the_settings_file(self) -> None:
        self.put("hoi4ci.toml", '[format]\nline_end = "lf"\ntext_indent = 0\n')
        self.put("common/a.txt", "a = {\r\nb = c\r\n}\r\n")
        self.put("localisation/english/a_l_english.yml", BOM + b'l_english:\r\n a: "b"\r\n')
        self.assertEqual(self.run_main(tool=format_files)[0], 1)
        self.assertEqual(self.run_main("--write", tool=format_files)[0], 0)
        self.assertEqual(self.get("common/a.txt"), b"a = {\n\tb = c\n}\n")
        self.assertEqual(self.get("localisation/english/a_l_english.yml"), BOM + b'l_english:\na: "b"\n')
        self.assertEqual(self.run_main(tool=format_files)[0], 0)

    def test_the_run_reads_only_the_folders_of_the_settings(self) -> None:
        self.put("hoi4ci.toml", '[files]\nfolders = ["common"]\nscript_types = ["txt"]\nexclude = ["common/tables/"]\n')
        for path in ("common/a.txt", "common/a.gfx", "common/tables/a.txt", "events/a.txt"):
            self.put(path, "a = {\nb = c\n}\n")
        code, out, _ = self.run_main("--write", tool=format_files)
        self.assertEqual(code, 0)
        self.assertIn("1 file(s) examined, 1 formatted", out)
        self.assertEqual(self.get("common/a.gfx"), b"a = {\nb = c\n}\n")
        self.assertEqual(self.get("common/tables/a.txt"), b"a = {\nb = c\n}\n")
        self.assertEqual(self.get("events/a.txt"), b"a = {\nb = c\n}\n")

    def test_report_only_does_not_fail(self) -> None:
        self.put("common/a.txt", "a = {\nb = c\n}\n")
        code, out, _ = self.run_main("--report-only", tool=format_files)
        self.assertEqual(code, 0)
        self.assertIn("not formatted: common/a.txt", out)
        self.assertEqual(self.get("common/a.txt"), b"a = {\nb = c\n}\n")

    def test_settings_file_that_is_not_correct(self) -> None:
        self.put("hoi4ci.toml", '[format]\nline_end = "mac"\n')
        self.put("common/a.txt", "a = {\nb = c\n}\n")
        code, _, err = self.run_main("--write", tool=format_files)
        self.assertEqual(code, 2)
        self.assertIn("hoi4ci.toml: [format] line_end", err)
        self.assertEqual(self.get("common/a.txt"), b"a = {\nb = c\n}\n")


if __name__ == "__main__":
    unittest.main()
