"""The rules of the linter.

Each rule has a name, a level and one line of text for the list of rules.
The level is "error" or "warning". A mod can change the level of a rule in its settings file.
docs/rules.md shows this list. A test makes sure that the two agree.
"""

from __future__ import annotations

from typing import NamedTuple


class Rule(NamedTuple):
    level: str
    text: str


RULES: dict[str, Rule] = {
    "brace-open": Rule("error", "A block has no closing brace."),
    "brace-close": Rule("error", "A closing brace has no opening brace."),
    "quote-open": Rule("error", "A quotation mark has no closing quotation mark on its line."),
    "stray-text": Rule("error", "Text is not in a block. Example: a letter at the top of a file."),
    "no-value": Rule("error", "`name =` has no value, or has two operators. The linter continues with the next pair."),
    "no-name": Rule("error", "`=` has no name before it."),
    "event-id-form": Rule("error", "An event ID does not have the form `namespace.number`."),
    "event-twice": Rule("error", "An event has two definitions."),
    "event-no-id": Rule("error", "An event in the `events` folder has no `id` line."),
    "event-two-ids": Rule("error", "An event in the `events` folder has two `id` lines."),
    "namespace-missing": Rule("error", "No file contains `add_namespace` for the namespace of an event."),
    "namespace-other-file": Rule("warning", "The `add_namespace` line for an event is in a different file."),
    "focus-twice": Rule("error", "A focus has two definitions."),
    "focus-no-id": Rule("error", "A focus has no `id` line."),
    "focus-two-ids": Rule("error", "A focus has two `id` lines."),
    "focus-unknown": Rule("warning", "`prerequisite`, `mutually_exclusive` or `relative_position_id` gives a focus "
                                     "that the mod does not define."),
    "text-no-bom": Rule("error", "A text file has no byte order mark."),
    "text-not-utf8": Rule("error", "A line of a text file is not valid UTF-8. The message gives the first such line."),
    "text-file-name": Rule("error", "The name of a text file does not end with `_l_<language>.yml`."),
    "text-language": Rule("error", "The language line and the file name give different languages."),
    "text-no-language": Rule("error", "A text file has no `l_<language>:` line."),
    "text-before-language": Rule("error", "A text file has an `l_<language>:` line, but there is text before it."),
    "text-line-form": Rule("error", "A text line does not have the form `key: \"text\"`. "
                                    "This rule also finds the markers of a merge conflict."),
    "text-key-twice": Rule("error", "A text key has two definitions. "
                                    "The linter counts the files in a `replace` folder as a different group."),
    "descriptor-missing": Rule("error", "`descriptor.mod` is missing."),
    "descriptor-field": Rule("error", "`descriptor.mod` has no `name=` line or no `supported_version=` line, "
                                      "or the value is empty."),
    "file-unreadable": Rule("error", "The linter cannot read a file or a folder. It continues with the other files."),
    "no-files": Rule("error", "The linter found no script files and no text files. The folder is possibly incorrect."),
}
