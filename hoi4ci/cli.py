"""The commands of the tools.

    python -m hoi4ci lint [options]      Find errors in the script files and the text files.
    python -m hoi4ci format [options]    Show the files that are not formatted, or format them.
    python -m hoi4ci --version           Show the version.

To see the options of a command: python -m hoi4ci <command> --help
"""

from __future__ import annotations

import sys

from . import __version__, format_files, lint

COMMANDS = {"lint": lint.main, "format": format_files.main}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["--version"]:
        print(f"hoi4ci {__version__}")
        return 0
    if argv[:1] in (["-h"], ["--help"]):
        print(__doc__.strip())
        return 0
    if not argv or argv[0] not in COMMANDS:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    return COMMANDS[argv[0]](argv[1:])
