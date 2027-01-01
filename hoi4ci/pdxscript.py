"""Shared code for the tools: find the mod files and read the game script.

The encoding contract
---------------------
read_file() reads a file as bytes and makes one character from each byte
(Latin-1). write_file() does the opposite. Thus:

  - A file with an incorrect encoding does not stop a tool.
  - A tool that writes a file does not change bytes that it did not touch.
  - Text from read_file() is NOT Unicode text. A character such as "A with a ring"
    is two characters in this text (\\xc3 \\x85). Unicode functions see the second
    one as a space. Thus do not use str.strip(), str.split(), str.splitlines() or
    str.lower() without arguments on this text, and use re.ASCII with \\s.
    Use ASCII_SPACE.
  - Never write this text with a different encoding than Latin-1. That would
    encode each character two times.
  - Before you print this text, use show().
"""

from __future__ import annotations

import os
import re
import stat
import sys
import tempfile
from typing import NamedTuple

from .config import Config

# The UTF-8 byte order mark, as three Latin-1 characters.
BOM = "\xef\xbb\xbf"

# The white space characters that the tools remove. See "The encoding contract".
ASCII_SPACE = " \t\n\r\f\v"


def find_files(root: str, errors: list[OSError] | None = None,
               config: Config | None = None) -> tuple[list[str], list[str]]:
    """Return the script files and the text files of the mod in `root`.

    The paths are relative to `root` and use forward slashes. The sequence is
    always the same. The function reads only the folders in the settings. If
    `errors` is a list, the function adds to it each folder that it cannot read.
    """
    config = config or Config()

    def failed(error: OSError) -> None:
        if errors is not None:
            errors.append(error)

    scripts: list[str] = []
    texts: list[str] = []
    try:
        entries = sorted(os.listdir(root))
    except OSError as error:
        failed(error)
        return scripts, texts
    for entry in entries:
        top = os.path.join(root, entry)
        if entry.lower() not in config.folders or not os.path.isdir(top):
            continue
        for folder, dirs, names in os.walk(top, onerror=failed):
            dirs.sort()
            for name in names:
                path = os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")
                kind = config.kind(path)
                if kind == "script":
                    scripts.append(path)
                elif kind == "text":
                    texts.append(path)
    return sorted(scripts), sorted(texts)


def read_file(path: str) -> str:
    """Read a file. Each byte becomes one character. See "The encoding contract"."""
    with open(path, "rb") as handle:
        return handle.read().decode("latin-1")


def write_file(path: str, data: str) -> None:
    """Write text that read_file() gave. Each character becomes one byte.

    The function replaces the file in one step: a reader sees the old file or the
    new file, not a part. A file that is there keeps its permissions.
    """
    path = os.path.realpath(path)
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except FileNotFoundError:
        umask = os.umask(0)
        os.umask(umask)
        mode = 0o666 & ~umask
    handle, temporary = tempfile.mkstemp(prefix=".hoi4ci-", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data.encode("latin-1"))
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def is_utf8(text: str) -> bool:
    """Return True if text from read_file() is valid UTF-8."""
    try:
        text.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return False
    return True


def show(text: str) -> str:
    """Make text from read_file() safe to print. The result is Unicode text."""
    return text.encode("latin-1", "replace").decode("utf-8", "replace")


def use_utf8_output() -> None:
    """Print UTF-8 on all systems. The Windows default cannot print all characters."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def workspace_path(root: str, file: str) -> str:
    """Return the path of a mod file from the folder of the repository. GitHub shows a message on a file by this path.

    `file` is relative to `root`. If the file is not in the repository, the function returns `file`.
    """
    workspace = os.environ.get("GITHUB_WORKSPACE") or os.getcwd()
    try:
        path = os.path.relpath(os.path.join(root, file), workspace).replace(os.sep, "/")
    except ValueError:  # On Windows, the two paths can be on different drives.
        return file
    return file if path == ".." or path.startswith("../") else path


def github_annotation(level: str, file: str, line: int, message: str) -> str:
    """Return a GitHub Actions workflow command that shows a message on a file.

    `level` is "error" or "warning". If `line` is 0, the command gives no line.
    """
    def data(text: str) -> str:
        return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    def prop(text: str) -> str:
        return data(text).replace(":", "%3A").replace(",", "%2C")

    place = f"file={prop(file)},line={line}" if line else f"file={prop(file)}"
    return f"::{level} {place}::{data(message)}"


class Token(NamedTuple):
    """One part of a script file.

    kind is "word", "str" (text in quotation marks), "op" (= < > and so on),
    "{", "}" or "badquote" (a quotation mark with no closing quotation mark).
    """

    kind: str
    text: str
    line: int


_SPACE = re.compile(r"\s+", re.ASCII)
_STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')
_BRACE = re.compile(r"[{}]")
_OPERATOR = re.compile(r"<=|>=|!=|==|[=<>]")
_WORD = re.compile(r'[^\s{}=<>#"]+', re.ASCII)


def tokenize(data: str) -> list[Token]:
    """Divide the contents of a script file into tokens.

    The function ignores comments and a byte order mark at the start. After a
    "badquote" token, it ignores the remainder of that line.
    """
    if data.startswith(BOM):
        data = data[len(BOM):]
    tokens: list[Token] = []
    for line_no, line in enumerate(data.split("\n"), start=1):
        if line.endswith("\r"):
            line = line[:-1]
        pos = 0
        while True:
            match = _SPACE.match(line, pos)
            if match:
                pos = match.end()
            if pos >= len(line) or line[pos] == "#":
                break
            match = _STRING.match(line, pos)
            if match:
                tokens.append(Token("str", match.group(1), line_no))
                pos = match.end()
                continue
            if line[pos] == '"':
                tokens.append(Token("badquote", "", line_no))
                break
            match = _BRACE.match(line, pos)
            if match:
                tokens.append(Token(match.group(), match.group(), line_no))
                pos = match.end()
                continue
            match = _OPERATOR.match(line, pos)
            if match:
                tokens.append(Token("op", match.group(), line_no))
                pos = match.end()
                continue
            match = _WORD.match(line, pos)
            if match:
                tokens.append(Token("word", match.group(), line_no))
                pos = match.end()
                continue
            raise ValueError(f"cannot read line {line_no}")  # A guard. No input gets here.
    return tokens
