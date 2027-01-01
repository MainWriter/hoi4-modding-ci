"""Linter for the script files and the text files of a mod.

    python -m hoi4ci lint                 Examine the mod in the current folder.
    python -m hoi4ci lint --root DIR      Examine the mod in DIR.
    python -m hoi4ci lint --report-only   Show the findings, but do not fail.

The linter changes no file. An error makes the run fail. A warning does not.
Exit codes: 0 = no errors. 1 = one or more errors. 2 = the folder does not exist,
or the settings file is not correct.
docs/rules.md gives the list of the rules.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import NamedTuple

from . import pdxscript
from .config import Config, ConfigError, load
from .pdxscript import ASCII_SPACE, BOM, Token, show

EVENT_KEYS = {"country_event", "news_event", "state_event", "unit_leader_event", "operative_leader_event"}
FOCUS_KEYS = {"focus", "shared_focus", "joint_focus"}
FOCUS_REFERENCE_KEYS = {"prerequisite", "mutually_exclusive"}
DESCRIPTOR_FIELDS = ("name", "supported_version")

_EVENT_ID = re.compile(r"^[A-Za-z0-9_\-]+\.\d+$", re.ASCII)
_EVENTS_DIR = re.compile(r"^events/", re.IGNORECASE)
_FOCUS_DIR = re.compile(r"^common/national_focus/", re.IGNORECASE)
_REPLACE_DIR = re.compile(r"/replace/", re.IGNORECASE)
_NAME_LANGUAGE = re.compile(r"_l_([a-z_]+)\.yml$", re.IGNORECASE)
_EMPTY_OR_COMMENT = re.compile(r"^\s*(?:#.*)?$", re.ASCII)
_LANGUAGE_LINE = re.compile(r"^\s*l_([a-z_]+):\s*(?:#.*)?$", re.ASCII)
_KEY_LINE = re.compile(r'^\s*([^\s:#"]+):(\d*)\s*"(.*)"\s*(?:#.*)?$', re.ASCII)
_KEY_START = re.compile(r'^\s*[^\s:#"]+:\d*\s*"', re.ASCII)


class Finding(NamedTuple):
    """One problem that the linter found."""

    file: str
    line: int
    level: str  # "error" or "warning"
    rule: str
    message: str


class Block:
    """An open block: its name, the line where it starts and the number of its `id` lines."""

    __slots__ = ("name", "line", "ids")

    def __init__(self, name: str, line: int) -> None:
        self.name = name
        self.line = line
        self.ids = 0


class Linter:
    """Examines the files of one mod and collects the findings. It changes no file."""

    def __init__(self, root: str, config: Config | None = None) -> None:
        self.root = root
        self.config = config or Config()
        self._reset()

    def _reset(self) -> None:
        """Remove the results of an earlier run."""
        self.findings: list[Finding] = []
        self.namespaces_in_file: dict[str, set[str]] = {}
        self.namespaces: set[str] = set()
        self.events: dict[str, tuple[str, int]] = {}
        self.event_definitions: list[tuple[str, int, str]] = []
        self.focuses: dict[str, tuple[str, int]] = {}
        self.focus_references: list[tuple[str, int, str]] = []
        self.text_keys: dict[str, dict[str, tuple[str, int]]] = {}

    def report(self, file: str, line: int, rule: str, message: str) -> None:
        """Add a finding. The settings of the mod give the level of the rule. A rule that is off adds nothing."""
        level = self.config.level(rule)
        if level != "off":
            self.findings.append(Finding(file, line, level, rule, message))

    def read(self, file: str) -> str | None:
        """Read a file. If that is not possible, add a finding and return None."""
        try:
            return pdxscript.read_file(os.path.join(self.root, file))
        except OSError as problem:
            self.report(file, 1, "file-unreadable",
                       f"The linter cannot read the file ({problem.strerror or problem}).")
            return None

    # ------------------------------------------------------------ script files

    def check_event_id(self, file: str, line: int, event_id: str) -> bool:
        if _EVENT_ID.match(event_id):
            return True
        self.report(file, line, "event-id-form",
                   f"The event ID '{show(event_id)}' does not have the form namespace.number.")
        return False

    def on_pair(self, file: str, stack: list[Block], key: str, value: str, line: int) -> None:
        """Examine one `key = value` pair. `stack` contains the open blocks."""
        parent = stack[-1].name if stack else ""

        if key == "add_namespace":
            self.namespaces_in_file.setdefault(file, set()).add(value)
            self.namespaces.add(value)
            return
        if key in EVENT_KEYS:  # country_event = namespace.1
            self.check_event_id(file, line, value)
            return
        if key == "id" and parent in EVENT_KEYS:
            if len(stack) == 1 and _EVENTS_DIR.match(file):  # a definition
                stack[-1].ids += 1
                if stack[-1].ids > 1:
                    self.report(file, line, "event-two-ids", "This event has two id lines. The game uses only one.")
                    return
                if self.check_event_id(file, line, value):
                    first = self.events.get(value)
                    if first:
                        self.report(file, line, "event-twice",
                                   f"The event '{show(value)}' has two definitions. "
                                   f"The first definition is at {first[0]}:{first[1]}.")
                    else:
                        self.events[value] = (file, line)
                        self.event_definitions.append((file, line, value))
            else:  # country_event = { id = namespace.1 }
                self.check_event_id(file, line, value)
            return
        if _FOCUS_DIR.match(file):
            if key == "id" and parent in FOCUS_KEYS:
                stack[-1].ids += 1
                if stack[-1].ids > 1:
                    self.report(file, line, "focus-two-ids", "This focus has two id lines. The game uses only one.")
                    return
                first = self.focuses.get(value)
                if first:
                    self.report(file, line, "focus-twice",
                               f"The focus '{show(value)}' has two definitions. "
                               f"The first definition is at {first[0]}:{first[1]}.")
                else:
                    self.focuses[value] = (file, line)
            elif key == "focus" and parent in FOCUS_REFERENCE_KEYS:
                self.focus_references.append((file, line, value))
            elif key == "relative_position_id":
                self.focus_references.append((file, line, value))

    def on_close(self, file: str, block: Block, stack: list[Block]) -> None:
        """Examine a block at its closing brace. `stack` contains the blocks that are open after it."""
        if block.ids:
            return
        if block.name in EVENT_KEYS and not stack and _EVENTS_DIR.match(file):
            self.report(file, block.line, "event-no-id", "This event has no id line.")
        elif block.name in FOCUS_KEYS and _FOCUS_DIR.match(file) and (not stack or stack[-1].name == "focus_tree"):
            self.report(file, block.line, "focus-no-id", "This focus has no id line.")

    def check_script(self, file: str) -> None:
        data = self.read(file)
        if data is None:
            return
        try:
            tokens: list[Token] = pdxscript.tokenize(data)  # The game accepts a byte order mark here.
        except ValueError as problem:
            self.report(file, 1, "file-unreadable", f"The linter cannot read the file ({problem}).")
            return
        count = len(tokens)
        stack: list[Block] = []
        i = 0
        while i < count:
            token = tokens[i]
            if token.kind == "badquote":
                self.report(file, token.line, "quote-open",
                           "A quotation mark has no closing quotation mark on this line.")
                i += 1
            elif token.kind == "}":
                if stack:
                    self.on_close(file, stack.pop(), stack)
                else:
                    self.report(file, token.line, "brace-close", "This closing brace has no opening brace.")
                i += 1
            elif token.kind == "{":
                stack.append(Block("", token.line))
                i += 1
            elif token.kind == "op":
                self.report(file, token.line, "no-name", f"'{token.text}' has no name before it.")
                i += 1
            elif i + 1 < count and tokens[i + 1].kind == "op":
                # name = value. `j` is the position of the value.
                operator = tokens[i + 1]
                j = i + 2
                while j < count and tokens[j].kind == "op":
                    j += 1
                reported = j > i + 2
                if reported:
                    self.report(file, token.line, "no-value",
                               f"'{show(token.text)}' has {j - i - 1} operators after it. Use only one.")
                value = tokens[j] if j < count else None
                if value is None or value.kind == "}":
                    if not reported:
                        self.report(file, token.line, "no-value",
                                   f"'{show(token.text)} {operator.text}' has no value.")
                    i = j  # The loop examines the closing brace.
                elif value.kind == "badquote":
                    i = j  # The loop reports it.
                elif value.kind == "{":
                    stack.append(Block(token.text, token.line))
                    i = j + 1
                elif j + 1 < count and tokens[j + 1].kind == "op":
                    # The next token is the name of the next pair. Thus this pair has no value.
                    # Do not use the next name as the value: the loop must examine that pair.
                    if not reported:
                        self.report(file, token.line, "no-value",
                                   f"'{show(token.text)} {operator.text}' has no value.")
                    i = j
                else:
                    if operator.text == "=" and not reported:
                        self.on_pair(file, stack, token.text, value.text, token.line)
                    i = j + 1
            else:
                # A value without a name. This is correct in a block (a list) and
                # incorrect outside all blocks.
                if not stack:
                    self.report(file, token.line, "stray-text",
                               f"The text '{show(token.text)}' is not in a block.")
                i += 1
        if stack:
            last = stack[-1]
            name = f"The block '{show(last.name)}'" if last.name else "The block"
            self.report(file, last.line, "brace-open",
                       f"{name} that starts here has no closing brace. "
                       f"The file needs {len(stack)} more closing brace(s).")

    def check_references(self) -> None:
        """Do the checks that need all script files."""
        for file, line, event_id in self.event_definitions:
            namespace = event_id.rsplit(".", 1)[0]
            if namespace in self.namespaces_in_file.get(file, ()):
                continue
            if namespace in self.namespaces:
                self.report(file, line, "namespace-other-file",
                             f"The line add_namespace = {show(namespace)} for the event "
                             f"'{show(event_id)}' is in a different file.")
            else:
                self.report(file, line, "namespace-missing",
                           f"No file contains add_namespace = {show(namespace)} for the event "
                           f"'{show(event_id)}'.")
        for file, line, focus in self.focus_references:
            if focus not in self.focuses:
                self.report(file, line, "focus-unknown",
                             f"This repository does not define the focus '{show(focus)}'. "
                             "This is correct only if a mod below this mod defines it.")

    # -------------------------------------------------------------- text files

    def check_text(self, file: str) -> None:
        data = self.read(file)
        if data is None:
            return
        if data.startswith(BOM):
            data = data[len(BOM):]
        else:
            self.report(file, 1, "text-no-bom",
                       'The file has no byte order mark. Save the file as "UTF-8 with BOM". '
                       "Without the mark, the game does not show the text.")
        lines = [line[:-1] if line.endswith("\r") else line for line in data.split("\n")]

        # Each character of `data` is one byte of the file. A line end is one byte in
        # UTF-8. Thus the linter can examine the bytes of each line.
        bad_lines = [number for number, line in enumerate(lines, start=1) if not pdxscript.is_utf8(line)]
        if bad_lines:
            more = f" {len(bad_lines) - 1} more line(s) have the same problem." if len(bad_lines) > 1 else ""
            self.report(file, bad_lines[0], "text-not-utf8", f"This line is not valid UTF-8.{more}")

        match = _NAME_LANGUAGE.search(file)
        name_language = match.group(1).lower() if match else None
        if not name_language:
            self.report(file, 1, "text-file-name",
                       "The file name must end with _l_<language>.yml. Example: _l_english.yml.")

        # A file in a "replace" folder defines a key again on purpose.
        # Thus the linter keeps those keys in a different group.
        group = "/replace" if _REPLACE_DIR.search(file) else ""
        language: str | None = None  # the language of the l_<language>: line above the current line
        sure = True                  # False if the file name gives a different language
        text_before = 0              # the first line with text above the l_<language>: line
        for line_no, line in enumerate(lines, start=1):
            if _EMPTY_OR_COMMENT.match(line):
                continue
            match = _LANGUAGE_LINE.match(line)
            if match:
                language = match.group(1)
                sure = not name_language or name_language == language
                if not sure:
                    self.report(file, line_no, "text-language",
                               f"The file name gives the language '{name_language}', "
                               f"but this line gives '{language}'.")
                continue
            match = _KEY_LINE.match(line)
            if not match:
                if not _KEY_START.match(line):
                    problem = 'This line does not have the form key: "text".'
                elif line.count('"') == 1:
                    problem = "The text has no closing quotation mark."
                else:
                    problem = "There is text after the closing quotation mark."
                self.report(file, line_no, "text-line-form", problem)
            if language is None:
                text_before = text_before or line_no
                continue
            if match and sure:
                # The linter does not guess a language. If the language is not sure, the
                # keys of the file are not in the search for keys with two definitions.
                key = match.group(1)
                keys = self.text_keys.setdefault(language + group, {})
                first = keys.get(key)
                if first:
                    self.report(file, line_no, "text-key-twice",
                               f"The text key '{show(key)}' has two definitions. "
                               f"The first definition is at {first[0]}:{first[1]}.")
                else:
                    keys[key] = (file, line_no)
        if language is None:
            self.report(file, 1, "text-no-language", "The file has no l_<language>: line.")
        elif text_before:
            self.report(file, text_before, "text-before-language",
                       "There is text before the l_<language>: line. Move the l_<language>: line to the top.")

    # -------------------------------------------------------------- descriptor

    def check_descriptor(self) -> None:
        file = "descriptor.mod"
        if not os.path.lexists(os.path.join(self.root, file)):
            self.report(file, 1, "descriptor-missing", "The file is missing.")
            return
        data = self.read(file)
        if data is None:
            return
        try:
            tokens = pdxscript.tokenize(data)
        except ValueError as problem:
            self.report(file, 1, "file-unreadable", f"The linter cannot read the file ({problem}).")
            return
        # Find the pairs `name = value` that are not in a block.
        values: dict[str, Token] = {}
        depth = 0
        for i, token in enumerate(tokens):
            if token.kind == "{":
                depth += 1
            elif token.kind == "}":
                depth = max(depth - 1, 0)
            elif (depth == 0 and token.kind == "word" and token.text in DESCRIPTOR_FIELDS and i + 2 < len(tokens)
                  and tokens[i + 1].text == "=" and tokens[i + 2].kind in ("word", "str")
                  and not (i + 3 < len(tokens) and tokens[i + 3].kind == "op")):
                values.setdefault(token.text, tokens[i + 2])
        for field in DESCRIPTOR_FIELDS:
            if field not in values:
                self.report(file, 1, "descriptor-field", f"The file has no {field}= line with a value.")
            elif not values[field].text.strip(ASCII_SPACE):
                self.report(file, values[field].line, "descriptor-field", f"The value of {field} is empty.")

    # --------------------------------------------------------------------- run

    def run(self) -> tuple[int, int]:
        """Examine all files. Return the number of script files and of text files.

        Each run starts again: the findings of an earlier run are not in the result.
        """
        self._reset()
        problems: list[OSError] = []
        scripts, texts = pdxscript.find_files(self.root, problems, self.config)
        for problem in problems:
            path = os.path.relpath(problem.filename, self.root).replace(os.sep, "/") if problem.filename else "."
            self.report(path, 1, "file-unreadable",
                       f"The linter cannot read the folder ({problem.strerror or problem}).")
        if not scripts and not texts:
            self.report(".", 1, "no-files",
                       "The linter found no script files and no text files. Is this the folder of the mod?")
        for file in scripts:
            self.check_script(file)
        self.check_references()
        for file in texts:
            self.check_text(file)
        self.check_descriptor()
        self.findings.sort(key=lambda finding: (finding.level == "error", finding.file, finding.line,
                                                finding.rule, finding.message))
        return len(scripts), len(texts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hoi4ci lint",
                                     description="Linter for the script files and the text files of a mod.")
    parser.add_argument("--root", default=".", help="the folder of the mod (default: the current folder)")
    parser.add_argument("--report-only", action="store_true", help="show the findings, but do not fail")
    args = parser.parse_args(argv)
    pdxscript.use_utf8_output()
    if not os.path.isdir(args.root):
        print(f"error: {args.root}: This folder does not exist.", file=sys.stderr)
        return 2
    try:
        config = load(args.root)
    except ConfigError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2

    linter = Linter(args.root, config)
    scripts, texts = linter.run()
    on_github = bool(os.environ.get("GITHUB_ACTIONS"))
    for finding in linter.findings:
        print(f"{finding.file}:{finding.line}: {finding.level} [{finding.rule}]: {finding.message}")
        if on_github:
            print(pdxscript.github_annotation(finding.level, pdxscript.workspace_path(args.root, finding.file),
                                              finding.line, finding.message))
    errors = sum(1 for finding in linter.findings if finding.level == "error")
    warnings = len(linter.findings) - errors
    print(f"{scripts} script file(s) and {texts} text file(s) examined: {errors} error(s), {warnings} warning(s)")
    return 1 if errors and not args.report_only else 0

