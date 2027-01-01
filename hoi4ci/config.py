"""The settings of a mod. The file hoi4ci.toml in the folder of the mod contains them.

All settings are optional. A mod with no settings file gets the default values:

    [files]
    folders = ["common", "events", "gfx", "history", "interface", "localisation", "map", "music", "portraits", "tutorial"]
    script_types = ["txt", "gfx", "gui", "asset"]
    exclude = []

    [format]
    line_end = "crlf"
    text_indent = 1

    [lint.rules]
    # rule-name = "error", "warning" or "off"

A name that the tools do not know is an error. Thus a typing error in the file cannot hide.
"""

from __future__ import annotations

import fnmatch
import os
import re
import tomllib
from dataclasses import dataclass, field
from typing import Any, Mapping

from .rules import RULES

CONFIG_FILE = "hoi4ci.toml"

DEFAULT_FOLDERS = ("common", "events", "gfx", "history", "interface", "localisation", "map", "music", "portraits",
                   "tutorial")
DEFAULT_SCRIPT_TYPES = ("txt", "gfx", "gui", "asset")
# These files are lists of words or tables of numbers. They are not script. The tools never read them.
ALWAYS_EXCLUDED = (
    "interface/credits.txt",
    "common/synchronized_dynamic_tokens/*",
    "map/buildings.txt",
    "map/railways.txt",
    "map/supply_nodes.txt",
    "map/unitstacks.txt",
    "map/weatherpositions.txt",
)
# The game reads text files only from this folder.
TEXT_FOLDER = "localisation"
LINE_ENDS = {"crlf": "\r\n", "lf": "\n"}
LEVELS = ("error", "warning", "off")
MAX_TEXT_INDENT = 8

_NAME = re.compile(r"^[A-Za-z0-9_\-]+$", re.ASCII)
_TABLES = {
    "files": ("folders", "script_types", "exclude"),
    "format": ("line_end", "text_indent"),
    "lint": ("rules",),
}


class ConfigError(Exception):
    """The settings file is not correct."""


@dataclass(frozen=True)
class Config:
    """The settings of one mod."""

    folders: tuple[str, ...] = DEFAULT_FOLDERS
    script_types: tuple[str, ...] = DEFAULT_SCRIPT_TYPES
    exclude: tuple[str, ...] = ()
    line_end: str = "\r\n"
    text_indent: str = " "
    rule_levels: Mapping[str, str] = field(default_factory=dict)

    def kind(self, path: str) -> str | None:
        """Return "script" or "text" for a file that the tools read, and None for each other file.

        `path` is relative to the folder of the mod and uses forward slashes.
        """
        lower = path.lower()
        top, slash, rest = lower.partition("/")
        if not slash or top not in self.folders:
            return None
        if any(fnmatch.fnmatchcase(lower, pattern) for pattern in ALWAYS_EXCLUDED + self.exclude):
            return None
        name = rest.rpartition("/")[2]
        extension = name.rpartition(".")[2] if "." in name else ""
        if top == TEXT_FOLDER:
            return "text" if extension == "yml" else None
        return "script" if extension in self.script_types else None

    def level(self, rule: str) -> str:
        """Return the level of a rule for this mod: "error", "warning" or "off"."""
        return self.rule_levels.get(rule) or RULES[rule].level


def _names(table: str, key: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and _NAME.match(item) for item in value):
        raise ConfigError(f"[{table}] {key} must be a list of names. A name can contain letters, digits, - and _.")
    return tuple(item.lower() for item in value)


def _patterns(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ConfigError('[files] exclude must be a list of paths, for example ["common/my_table.txt"]. '
                          "A path can contain *. A path that ends with / is a folder.")
    patterns = []
    for item in value:
        pattern = item.replace("\\", "/").lower()
        patterns.append(pattern + "*" if pattern.endswith("/") else pattern)
    return tuple(patterns)


def from_dict(data: Mapping[str, Any]) -> Config:
    """Make the settings from the contents of a settings file. Raise ConfigError if a value is not correct."""
    for table, keys in data.items():
        if table not in _TABLES:
            raise ConfigError(f"[{table}] is not a table of the settings. The tables are: "
                              + ", ".join(f"[{name}]" for name in _TABLES) + ".")
        if not isinstance(keys, dict):
            raise ConfigError(f"{table} must be a table: write [{table}] on its own line.")
        for key in keys:
            if key not in _TABLES[table]:
                raise ConfigError(f"[{table}] {key} is not a setting. The settings of [{table}] are: "
                                  + ", ".join(_TABLES[table]) + ".")
    values: dict[str, Any] = {}

    files = data.get("files", {})
    if "folders" in files:
        values["folders"] = _names("files", "folders", files["folders"])
    if "script_types" in files:
        types = files["script_types"]
        if isinstance(types, list):
            # ".txt" and "txt" are the same type.
            types = [item[1:] if isinstance(item, str) and item.startswith(".") else item for item in types]
        values["script_types"] = _names("files", "script_types", types)
    if "exclude" in files:
        values["exclude"] = _patterns(files["exclude"])

    style = data.get("format", {})
    if "line_end" in style:
        if style["line_end"] not in LINE_ENDS:
            raise ConfigError('[format] line_end must be "crlf" (Windows line ends) or "lf" (Unix line ends).')
        values["line_end"] = LINE_ENDS[style["line_end"]]
    if "text_indent" in style:
        indent = style["text_indent"]
        if isinstance(indent, bool) or not isinstance(indent, int) or not 0 <= indent <= MAX_TEXT_INDENT:
            raise ConfigError("[format] text_indent must be the number of spaces before a text key: "
                              f"a number from 0 to {MAX_TEXT_INDENT}.")
        values["text_indent"] = " " * indent

    levels = data.get("lint", {}).get("rules", {})
    if not isinstance(levels, dict):
        raise ConfigError("[lint.rules] must be a table: write [lint.rules] on its own line.")
    for rule, level in levels.items():
        if rule not in RULES:
            raise ConfigError(f"[lint.rules] {rule} is not a rule of the linter. docs/rules.md gives the list.")
        if level not in LEVELS:
            raise ConfigError(f'[lint.rules] {rule} must be "error", "warning" or "off".')
    if levels:
        values["rule_levels"] = dict(levels)
    return Config(**values)


def load(root: str) -> Config:
    """Read the settings of the mod in `root`. A mod with no settings file gets the default values.

    Raise ConfigError if the file is not correct. The message starts with the name of the file.
    """
    path = os.path.join(root, CONFIG_FILE)
    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError:
        return Config()
    except OSError as problem:
        raise ConfigError(f"{CONFIG_FILE}: {problem.strerror or problem}") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as problem:
        raise ConfigError(f"{CONFIG_FILE}: The file is not valid TOML ({problem}).") from None
    try:
        return from_dict(data)
    except ConfigError as problem:
        raise ConfigError(f"{CONFIG_FILE}: {problem}") from None
