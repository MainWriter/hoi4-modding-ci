"""Tests for the linter and the tokenizer. They use only the standard library."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from hoi4ci import lint, pdxscript

from .modcase import BOM, ModCase


class TokenizeTest(unittest.TestCase):
    def test_kinds_and_lines(self) -> None:
        tokens = pdxscript.tokenize('a = { b >= 2 } # c = d\nname = "x y"')
        self.assertEqual([token.kind for token in tokens],
                         ["word", "op", "{", "word", "op", "word", "}", "word", "op", "str"])
        self.assertEqual(tokens[-1].text, "x y")
        self.assertEqual(tokens[-1].line, 2)

    def test_byte_order_mark_is_not_a_token(self) -> None:
        for data in ('\xef\xbb\xbfKEY = {', '\xef\xbb\xbf# header\nKEY = {'):
            with self.subTest(data=data):
                self.assertEqual([token.text for token in pdxscript.tokenize(data)], ["KEY", "=", "{"])
        # Only a mark at the start is a mark.
        self.assertEqual(pdxscript.tokenize('a = \xef\xbb\xbf')[-1].text, '\xef\xbb\xbf')

    def test_letters_that_contain_a_space_byte(self) -> None:
        tokens = pdxscript.tokenize('n\xc3\x85 = \xc3\xa0 "x \xc3\x85"')
        self.assertEqual([token.text for token in tokens], ['n\xc3\x85', '=', '\xc3\xa0', 'x \xc3\x85'])

    def test_open_quotation_mark(self) -> None:
        tokens = pdxscript.tokenize('a = "b\nc = d')
        self.assertEqual([token.kind for token in tokens], ["word", "op", "badquote", "word", "op", "word"])


class LintScriptTest(ModCase):
    def test_correct_mod_has_no_findings(self) -> None:
        self.put("events/a.txt", "add_namespace = ns\ncountry_event = { id = ns.1 }\n")
        self.put("common/national_focus/a.txt",
                 "focus_tree = {\n\tfocus = { id = A }\n\tfocus = { id = B prerequisite = { focus = A } }\n}\n")
        self.put("localisation/english/a_l_english.yml", BOM + b'l_english:\n ns.1.t: "Title"\n')
        self.assertEqual(self.rules(), [])

    def test_braces(self) -> None:
        self.put("common/a.txt", "a = {\n")
        self.put("common/b.txt", "a = { }\n}\n")
        self.assertEqual(sorted(self.rules()), ["brace-close", "brace-open"])

    def test_quotation_mark_and_stray_text(self) -> None:
        self.put("common/a.txt", 'a = "b\n')
        self.put("events/b.txt", "l add_namespace = ns\n")
        self.assertEqual(sorted(self.rules()), ["quote-open", "stray-text"])

    def test_no_name_and_no_value(self) -> None:
        self.put("common/a.txt", "a = { = b }\nc = { d = }\n")
        self.assertEqual(sorted(self.rules()), ["no-name", "no-value"])

    def test_byte_order_mark_in_script_is_accepted(self) -> None:
        self.put("common/a.txt", BOM + b"a = b\n")
        self.assertEqual(self.rules(), [])

    def test_word_lists_and_tools_are_ignored(self) -> None:
        self.put("common/a.txt", "a = b\n")
        self.put("interface/credits.txt", "Thanks to all\n")
        self.put("common/synchronized_dynamic_tokens/a.txt", "word\n")
        self.put("tools/a.txt", "}\n")
        self.assertEqual(self.rules(), [])

    def test_tables_of_the_map_are_ignored(self) -> None:
        self.put("common/a.txt", "a = b\n")
        self.put("map/buildings.txt", "1;arms_factory;2914.00;9.50;1693.00;-1.57;0\n")
        self.put("map/supply_nodes.txt", "1 2914\n")
        self.assertEqual(self.rules(), [])

    def test_script_in_the_other_folders_of_the_mod(self) -> None:
        for path in ("gfx/entities/a.asset", "map/strategicregions/a.txt", "music/a.asset", "portraits/a.txt",
                     "tutorial/a.txt"):
            self.put(path, "a = {\n")
        self.assertEqual(self.rules(), ["brace-open"] * 5)

    def test_event_ids(self) -> None:
        self.put("events/a.txt",
                 "add_namespace = ns\n"
                 "country_event = { id = ns.1 }\n"
                 "country_event = { id = ns.1 }\n"
                 "country_event = { id = ns.2a }\n"
                 "country_event = { id = other.1 }\n"
                 "country_event = { id = ns.3 option = { country_event = ns.17b } }\n")
        self.put("events/b.txt", "add_namespace = far\n")
        self.put("events/c.txt", "country_event = { id = far.1 }\n")
        self.assertEqual(sorted(self.rules()),
                         ["event-id-form", "event-id-form", "event-twice", "namespace-missing", "namespace-other-file"])

    def test_focuses(self) -> None:
        self.put("common/national_focus/a.txt",
                 "focus_tree = {\n"
                 "\tfocus = { id = A }\n"
                 "\tfocus = { id = A }\n"
                 "\tfocus = { id = B prerequisite = { focus = GONE } relative_position_id = A }\n"
                 "}\n")
        self.assertEqual(sorted(self.rules()), ["focus-twice", "focus-unknown"])


class LintTextTest(ModCase):
    def test_no_byte_order_mark(self) -> None:
        self.put("localisation/english/a_l_english.yml", b'l_english:\n a: "b"\n')
        self.assertEqual(self.rules(), ["text-no-bom"])

    def test_not_utf8(self) -> None:
        self.put("localisation/english/a_l_english.yml", BOM + b'l_english:\n a: "\xe9"\n')
        self.assertEqual(self.rules(), ["text-not-utf8"])

    def test_file_name_and_language(self) -> None:
        self.put("localisation/english/a.yml", BOM + b'l_english:\n a: "b"\n')
        self.put("localisation/english/b_l_french.yml", BOM + b'l_english:\n c: "d"\n')
        self.put("localisation/english/c_l_english.yml", BOM + b"# empty\n")
        self.assertEqual(sorted(self.rules()), ["text-file-name", "text-language", "text-no-language"])

    def test_line_form(self) -> None:
        self.put("localisation/english/a_l_english.yml",
                 BOM + b'l_english:\n a: "no end\n<<<<<<< HEAD\n b:0 "old form" # comment\n')
        self.assertEqual(self.rules(), ["text-line-form", "text-line-form"])

    def test_text_before_language_line(self) -> None:
        self.put("localisation/english/a_l_english.yml", BOM + b' a: "b"\nl_english:\n')
        self.assertEqual(self.rules(), ["text-before-language"])

    def test_key_twice(self) -> None:
        self.put("localisation/english/a_l_english.yml", BOM + b'l_english:\n a: "1"\n a: "2"\n')
        self.put("localisation/english/b_l_english.yml", BOM + b'l_english:\n a: "3"\n')
        self.put("localisation/english/replace/c_l_english.yml", BOM + b'l_english:\n a: "4"\n')
        self.assertEqual(self.rules(), ["text-key-twice", "text-key-twice"])


class RecoveryTest(ModCase):
    """An incorrect pair must not hide the pairs and the blocks after it."""

    def test_missing_value_keeps_the_next_pair(self) -> None:
        self.put("events/a.txt", "add_namespace = ns\ncountry_event = {\n\ttitle =\n\tid = ns.1\n}\n")
        self.assertEqual(self.findings(), [("events/a.txt", 3, "no-value")])

    def test_missing_value_keeps_the_next_block(self) -> None:
        self.put("common/national_focus/a.txt",
                 "focus_tree = {\n\tid =\n\tfocus = { id = A }\n\tfocus = { id = A }\n}\n")
        self.assertEqual(self.findings(), [("common/national_focus/a.txt", 2, "no-value"),
                                           ("common/national_focus/a.txt", 4, "focus-twice")])

    def test_missing_value_before_a_namespace_line(self) -> None:
        self.put("events/a.txt", "x =\nadd_namespace = ns\ncountry_event = { id = ns.1 }\n")
        self.assertEqual(self.findings(), [("events/a.txt", 1, "no-value")])

    def test_two_operators_give_one_finding(self) -> None:
        self.put("common/a.txt", "a = {\n\tb = = c\n\td = e\n}\n")
        self.assertEqual(self.findings(), [("common/a.txt", 2, "no-value")])

    def test_missing_value_at_the_end_of_a_block_and_of_a_file(self) -> None:
        self.put("common/a.txt", "a = { b = }\nc = { d = e }\nf =")
        self.assertEqual(self.findings(), [("common/a.txt", 1, "no-value"), ("common/a.txt", 3, "no-value")])

    def test_comparisons_are_correct(self) -> None:
        self.put("common/a.txt", "a = {\n\tdate > 1936.1.1\n\tb < 3 c >= 4\n\tcolor = rgb { 1 2 3 }\n\td = e\n}\n")
        self.assertEqual(self.findings(), [])


class IdTest(ModCase):
    def test_event_without_id_and_with_two_ids(self) -> None:
        self.put("events/a.txt",
                 "add_namespace = ns\n"
                 "country_event = {\n\ttitle = t\n}\n"
                 "country_event = {\n\tid = ns.1\n\tid = ns.2\n}\n"
                 "country_event = { id = ns.3 option = { country_event = { id = ns.1 days = 2 } } }\n")
        self.assertEqual(self.findings(), [("events/a.txt", 2, "event-no-id"), ("events/a.txt", 7, "event-two-ids")])

    def test_event_blocks_in_other_folders_need_no_id(self) -> None:
        self.put("common/on_actions/a.txt", "on_actions = { on_startup = { effect = { country_event = { days = 1 } } } }\n")
        self.assertEqual(self.findings(), [])

    def test_focus_without_id_and_with_two_ids(self) -> None:
        self.put("common/national_focus/a.txt",
                 "focus_tree = {\n"
                 "\tfocus = { x = 1 }\n"
                 "\tfocus = { id = A id = B }\n"
                 "\tfocus = { id = C prerequisite = { focus = A } }\n"
                 "}\n"
                 "shared_focus = { icon = x }\n")
        self.assertEqual(self.findings(), [("common/national_focus/a.txt", 2, "focus-no-id"),
                                           ("common/national_focus/a.txt", 3, "focus-two-ids"),
                                           ("common/national_focus/a.txt", 6, "focus-no-id")])

    def test_focus_of_a_different_mod_is_a_warning(self) -> None:
        self.put("common/national_focus/a.txt", "focus_tree = { focus = { id = A prerequisite = { focus = VANILLA } } }\n")
        linter = lint.Linter(self.root)
        linter.run()
        self.assertEqual([(finding.level, finding.rule) for finding in linter.findings], [("warning", "focus-unknown")])
        self.assertEqual(self.run_main()[0], 0)


class EncodingTest(ModCase):
    def test_incorrect_bytes_give_the_line(self) -> None:
        self.put("localisation/english/a_l_english.yml",
                 BOM + 'l_english:\n a: "\u00e9"\n'.encode("utf-8") + b' b: "\xe9"\n c: "ok"\n d: "\xff"\n')
        linter = lint.Linter(self.root)
        linter.run()
        self.assertEqual([(f.line, f.rule) for f in linter.findings], [(3, "text-not-utf8")])
        self.assertIn("1 more line(s)", linter.findings[0].message)

    def test_byte_order_mark_is_necessary_also_with_other_errors(self) -> None:
        self.put("localisation/english/a_l_english.yml", b'l_english:\n a: "\xe9"\n')
        self.assertEqual(self.findings(), [("localisation/english/a_l_english.yml", 1, "text-no-bom"),
                                           ("localisation/english/a_l_english.yml", 2, "text-not-utf8")])

    def test_letters_that_contain_a_space_byte(self) -> None:
        # "A with a ring" is C3 85 and "a with a grave" is C3 A0. Unicode sees 85 and A0 as a space.
        self.put("localisation/english/a_l_english.yml",
                 BOM + 'l_english:\n \u00c5: "\u00c5"\n k\u00e0: "x \u00e0"\n'.encode("utf-8"))
        self.put("common/a.txt", 'a = { name = "\u00c5" key_\u00e0 = \u00c5 }\n'.encode("utf-8"))
        self.assertEqual(self.findings(), [])

    def test_messages_show_the_correct_letters(self) -> None:
        self.put("localisation/english/a_l_english.yml",
                 BOM + 'l_english:\n \u00c5: "1"\n \u00c5: "2"\n'.encode("utf-8"))
        linter = lint.Linter(self.root)
        linter.run()
        self.assertIn("'\u00c5'", linter.findings[0].message)


class LanguageLineTest(ModCase):
    FILE = "localisation/english/a_l_english.yml"

    def test_no_language_line(self) -> None:
        self.put(self.FILE, BOM + b' a: "1"\n b: "2"\n')
        self.assertEqual(self.findings(), [(self.FILE, 1, "text-no-language")])

    def test_language_line_in_an_incorrect_position(self) -> None:
        self.put(self.FILE, BOM + b'# note\n\n a: "1"\n b: "2"\nl_english:\n c: "3"\n')
        self.assertEqual(self.findings(), [(self.FILE, 3, "text-before-language")])

    def test_keys_with_no_sure_language_are_not_in_the_search(self) -> None:
        self.put(self.FILE, BOM + b'l_english:\n a: "1"\n')
        self.put("localisation/english/b_l_english.yml", BOM + b' a: "2"\n')                # no language line
        self.put("localisation/english/c_l_english.yml", BOM + b' a: "3"\nl_english:\n')    # key before the line
        self.put("localisation/russian/d_l_russian.yml", BOM + b'l_english:\n a: "4"\n')    # a copied file
        self.assertEqual(sorted(rule for _, _, rule in self.findings()),
                         ["text-before-language", "text-language", "text-no-language"])

    def test_languages_are_different_groups(self) -> None:
        self.put(self.FILE, BOM + b'l_english:\n a: "1"\n')
        self.put("localisation/russian/a_l_russian.yml", BOM + b'l_russian:\n a: "1"\n')
        self.assertEqual(self.findings(), [])

    def test_quotation_marks(self) -> None:
        self.put(self.FILE, BOM + b'l_english:\n a: "no end\n b: "end" more\n c: "he said "yes" to it" # "note"\n d\n')
        linter = lint.Linter(self.root)
        linter.run()
        self.assertEqual([(f.line, f.rule) for f in linter.findings], [(2, "text-line-form"), (3, "text-line-form"), (5, "text-line-form")])
        self.assertIn("no closing quotation mark", linter.findings[0].message)
        self.assertIn("after the closing quotation mark", linter.findings[1].message)
        self.assertIn("form key", linter.findings[2].message)


class DescriptorTest(ModCase):
    def setUp(self) -> None:
        super().setUp()
        self.put("common/a.txt", "a = b\n")

    def rules_for(self, descriptor: str) -> list[str]:
        self.put("descriptor.mod", descriptor)
        return self.rules()

    def test_correct_forms(self) -> None:
        for descriptor in ('name="Test"\nsupported_version="1.*"\n', "\ufeffname = Test\nsupported_version = 1.14.*\n",
                           'version="1"\ntags={\n\t"Fixes"\n}\nname="A"\nsupported_version="1.*"'):
            with self.subTest(descriptor=descriptor):
                self.assertEqual(self.rules_for(descriptor), [])

    def test_incorrect_forms(self) -> None:
        for descriptor in ('name=""\nsupported_version="1.*"\n',           # an empty value
                           'name=" "\nsupported_version="1.*"\n',
                           '#name="Test"\nsupported_version="1.*"\n',       # in a comment
                           'x = { name="Test" }\nsupported_version="1.*"\n',  # in a block
                           'name={ "Test" }\nsupported_version="1.*"\n',    # a block, not a value
                           'name=\nsupported_version="1.*"\n',
                           'name_x="Test"\nsupported_version="1.*"\n',
                           'name="Test"\n'):
            with self.subTest(descriptor=descriptor):
                self.assertEqual(self.rules_for(descriptor), ["descriptor-field"])

    def test_missing_file(self) -> None:
        os.remove(os.path.join(self.root, "descriptor.mod"))
        self.assertEqual(self.rules(), ["descriptor-missing"])


class RunTest(ModCase):
    def test_file_that_the_linter_cannot_read(self) -> None:
        self.put("common/a.txt", "a = {\n")
        self.put("common/b.txt", "b = c\n")
        self.put("localisation/english/a_l_english.yml", BOM + b'l_english:\n a: "1"\n a: "2"\n')
        read = pdxscript.read_file

        def fail_for_b(path: str) -> str:
            if path.endswith("b.txt"):
                raise PermissionError(13, "Permission denied", path)
            return read(path)

        with mock.patch.object(pdxscript, "read_file", fail_for_b):
            findings = self.findings()
        self.assertEqual(findings, [("common/a.txt", 1, "brace-open"), ("common/b.txt", 1, "file-unreadable"),
                                    ("localisation/english/a_l_english.yml", 3, "text-key-twice")])

    def test_folder_that_the_linter_cannot_read(self) -> None:
        self.put("common/a.txt", "a = b\n")
        walk = os.walk

        def fail_walk(top, onerror=None, **options):
            onerror(PermissionError(13, "Permission denied", os.path.join(top, "locked")))
            return walk(top, onerror=onerror, **options)

        with mock.patch.object(pdxscript.os, "walk", fail_walk):
            self.assertEqual(self.findings(), [("common/locked", 1, "file-unreadable")])

    def test_descriptor_that_is_a_folder(self) -> None:
        self.put("common/a.txt", "a = b\n")
        os.remove(os.path.join(self.root, "descriptor.mod"))
        os.mkdir(os.path.join(self.root, "descriptor.mod"))
        self.assertEqual(self.rules(), ["file-unreadable"])

    def test_second_run_gives_the_same_result(self) -> None:
        self.put("events/a.txt", "add_namespace = ns\ncountry_event = { id = ns.1 }\ncountry_event = { id = ns.1 }\n")
        self.put("common/national_focus/a.txt", "focus_tree = { focus = { id = A } focus = { id = A } }\n")
        self.put("localisation/english/a_l_english.yml", BOM + b'l_english:\n a: "1"\n a: "2"\n')
        linter = lint.Linter(self.root)
        linter.run()
        first = list(linter.findings)
        self.assertEqual(len(first), 3)
        linter.run()
        self.assertEqual(linter.findings, first)
        self.assertEqual(lint.Linter(self.root).run(), (2, 1))

    def test_sequence_of_files_and_findings(self) -> None:
        for name in ("b", "a", "C", "sub/z", "sub/a"):
            self.put(f"common/{name}.txt", "}\n}\n")
        self.put("events/a.txt", "}\n")
        self.assertEqual(pdxscript.find_files(self.root)[0],
                         ["common/C.txt", "common/a.txt", "common/b.txt", "common/sub/a.txt", "common/sub/z.txt",
                          "events/a.txt"])
        findings = self.findings()
        self.assertEqual(findings, sorted(findings))
        self.assertEqual(len(findings), 11)

    def test_only_the_mod_folders_are_read(self) -> None:
        self.put("common/a.txt", "a = b\n")
        for path in (".git/common/a.txt", ".github/workflows/a.yml", "tools/common/a.txt", "gfx/a.dds",
                     "README.txt", "docs/data.txt", "sound/a.txt"):
            self.put(path, "}\n")
        self.assertEqual(self.findings(), [])

    def test_the_linter_changes_no_file(self) -> None:
        self.put("common/a.txt", "a = {\r\n  b = c   \n")
        self.put("localisation/english/a_l_english.yml", b'l_english:\n a: "\xe9"\n')
        before = self.snapshot()
        self.assertEqual(self.run_main()[0], 1)
        self.assertEqual(self.snapshot(), before)

    def test_folder_that_does_not_exist_and_folder_with_no_files(self) -> None:
        code, out, err = self.run_main(root=os.path.join(self.root, "no-such-folder"))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("does not exist", err)
        self.put("tools/a.txt", "a = b\n")
        self.assertEqual(self.rules(), ["no-files"])
        self.assertEqual(self.run_main()[0], 1)

    def test_exit_codes_and_output(self) -> None:
        self.put("common/a.txt", "a = b\n")
        self.assertEqual(self.run_main(), (0, "1 script file(s) and 0 text file(s) examined: 0 error(s), 0 warning(s)\n", ""))
        self.put("common/a.txt", "a = {\n")
        code, out, _ = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("common/a.txt:1: error [brace-open]: ", out)
        self.assertNotIn("::error", out)


class AnnotationTest(ModCase):
    def test_form(self) -> None:
        self.assertEqual(pdxscript.github_annotation("error", "common/a.txt", 3, "Text"),
                         "::error file=common/a.txt,line=3::Text")
        self.assertEqual(pdxscript.github_annotation("warning", "a.txt", 0, "Text"), "::warning file=a.txt::Text")

    def test_special_characters(self) -> None:
        self.assertEqual(pdxscript.github_annotation("error", "a,b:c%d.txt", 1, "50% of a,b: c\r\nd"),
                         "::error file=a%2Cb%3Ac%25d.txt,line=1::50%25 of a,b: c%0D%0Ad")

    def test_linter_output_on_github(self) -> None:
        self.put("history/countries/APA - People's, Army.txt", "a = {\n")
        self.put("common/national_focus/a.txt", "focus_tree = { focus = { id = A prerequisite = { focus = B } } }\n")
        code, out, _ = self.run_main(github=True)
        self.assertEqual(code, 1)
        self.assertIn("::error file=history/countries/APA - People's%2C Army.txt,line=1::The block 'a'", out)
        self.assertIn("::warning file=common/national_focus/a.txt,line=1::", out)


if __name__ == "__main__":
    unittest.main()
