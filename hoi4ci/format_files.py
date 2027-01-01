"""Formatter for the script files and the text files of a mod.

    python -m hoi4ci format                 Show the files that are not formatted. Change nothing.
    python -m hoi4ci format --write         Format the files.
    python -m hoi4ci format --root DIR      Use the mod in DIR.
    python -m hoi4ci format --report-only   Show the files, but do not fail.

The formatter changes only spaces, tabs and line ends:

    script files (.txt .gfx .gui .asset)  One tab at the start of a line for each open brace.
    text files (.yml)                     One space before a key. UTF-8 with a byte order mark.
    all files                             No space or tab at the end of a line. Windows line ends.
                                          One line end at the end of the file.

The settings file of the mod can change the line ends and the number of spaces before a key.

The formatter does not change the text between the first and the last visible
character of a line. It makes sure of this before it writes a file.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

from . import pdxscript
from .config import Config, ConfigError, load
from .pdxscript import ASCII_SPACE, BOM

_DEFAULT = Config()

_LINE_END = re.compile(r"\r?\n")
_BLANK = re.compile(r"^\s*$", re.ASCII)
_TEXT_COMMENT = re.compile(r"^\s*#", re.ASCII)
_TEXT_LANGUAGE = re.compile(r"^\s*l_[a-z_]+:\s*(?:#.*)?$", re.ASCII)
_TEXT_KEY = re.compile(r'^\s*[^\s:#"]+:\d*\s*"', re.ASCII)


def lines_of(data: str) -> list[str]:
    """Return the lines without line ends and without empty lines at the end."""
    lines = _LINE_END.split(data)
    while lines and _BLANK.match(lines[-1]):
        lines.pop()
    return lines


def format_script(data: str, config: Config = _DEFAULT) -> str | None:
    """Return the formatted script. Return None if it is not safe to format it."""
    original = data
    bom = ""
    if data.startswith(BOM):
        bom, data = BOM, data[len(BOM):]
    lines = lines_of(data)
    if not lines:
        # A file with no text stays as it is. A mod uses such files to replace files of the game.
        return original
    out: list[str] = []
    depth = 0
    for line in lines:
        body = line.strip(ASCII_SPACE)
        if not body:
            out.append("")
            continue
        # The tokenizer of the linter finds the braces. It ignores the braces in
        # quotation marks and in comments. Thus the two tools always agree.
        kinds = [token.kind for token in pdxscript.tokenize(body)]
        if "badquote" in kinds:
            return None  # A quotation mark has no closing quotation mark.
        start = depth
        for kind in kinds:
            if kind == "{":
                depth += 1
            elif kind == "}":
                depth -= 1
                if depth < 0:
                    return None  # A closing brace has no opening brace.
        leading = next((index for index, kind in enumerate(kinds) if kind != "}"), len(kinds))
        out.append("\t" * (start - leading) + body)
    if depth != 0:
        return None  # A block has no closing brace. The linter reports this.
    return bom + config.line_end.join(out) + config.line_end


def format_text(data: str, config: Config = _DEFAULT) -> str | None:
    """Return the formatted text file. Return None if the file is not valid UTF-8."""
    if not pdxscript.is_utf8(data):
        return None  # A byte order mark on such a file would be incorrect.
    if data.startswith(BOM):
        data = data[len(BOM):]
    lines = lines_of(data)
    if not lines:
        return BOM  # An empty file gets only the byte order mark.
    out: list[str] = []
    for line in lines:
        line = line.rstrip(ASCII_SPACE)
        if _TEXT_COMMENT.match(line):
            pass  # Keep the indent of a comment.
        elif _TEXT_LANGUAGE.match(line):
            line = line.lstrip(ASCII_SPACE)
        elif _TEXT_KEY.match(line):
            line = config.text_indent + line.lstrip(ASCII_SPACE)
        out.append(line)
    return BOM + config.line_end.join(out) + config.line_end


def fingerprint(data: str) -> str:
    """Return the part of a file that the formatter must not change.

    This function does not use the functions of the formatter. Thus an error in
    lines_of() cannot hide itself.
    """
    if data.startswith(BOM):
        data = data[len(BOM):]
    lines = [line.strip(ASCII_SPACE) for line in data.split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def run(root: str, write: bool, config: Config = _DEFAULT) -> tuple[int, list[str], list[str], list[str]]:
    """Format or examine all files.

    Return the file count, the changed files, the skipped files and the failed files.
    A failed file is a file where the result changes more than spaces. This is an
    error in the formatter. The formatter does not write such a file.
    """
    scripts, texts = pdxscript.find_files(root, None, config)
    changed: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []
    for file, formatter in [(f, format_script) for f in scripts] + [(f, format_text) for f in texts]:
        path = os.path.join(root, file)
        before = pdxscript.read_file(path)
        after = formatter(before, config)
        if after is None:
            skipped.append(file)
            continue
        if after == before:
            continue
        if fingerprint(before) != fingerprint(after):
            failed.append(file)
            continue
        changed.append(file)
        if write:
            pdxscript.write_file(path, after)
    return len(scripts) + len(texts), changed, skipped, failed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hoi4ci format",
                                     description="Formatter for the script files and the text files of a mod.")
    parser.add_argument("--write", action="store_true", help="format the files (default: only show them)")
    parser.add_argument("--root", default=".", help="the folder of the mod (default: the current folder)")
    parser.add_argument("--report-only", action="store_true", help="show the files, but do not fail")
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

    try:
        total, changed, skipped, failed = run(args.root, args.write, config)
    except OSError as problem:
        print(f"error: {problem.filename}: {problem.strerror or problem}", file=sys.stderr)
        return 2
    if not total:
        print("error: The formatter found no script files and no text files. Is this the folder of the mod?",
              file=sys.stderr)
        return 2
    for file in failed:
        print(f"ERROR: {file}: the result changes more than spaces. The formatter did not write the file.")
    for file in skipped:
        reason = ("the file is not valid UTF-8" if file.lower().endswith(".yml")
                  else "the braces or the quotation marks do not agree")
        print(f"skipped: {file} ({reason})")
    on_github = bool(os.environ.get("GITHUB_ACTIONS"))
    for file in changed:
        print(("formatted: " if args.write else "not formatted: ") + file)
        if on_github and not args.write:
            print(pdxscript.github_annotation("error", pdxscript.workspace_path(args.root, file), 0,
                                              "The file is not formatted. Run the formatter with --write."))
    state = "formatted" if args.write else "not formatted"
    print(f"{total} file(s) examined, {len(changed)} {state}, {len(skipped)} skipped, {len(failed)} failed")
    if failed:
        return 2
    return 1 if changed and not args.write and not args.report_only else 0

