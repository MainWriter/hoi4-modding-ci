# hoi4-modding-ci

Checks for the files of a Hearts of Iron IV mod.
You can use them in GitHub Actions and on your computer.

- The linter finds errors in the script files and the text files.
- The formatter gives all files the same indent and the same line ends.

The checks need Python 3.11 or later. They need no other packages and they do not need the game.

## Add the checks to your mod

1. Make the file `.github/workflows/checks.yml` in the repository of your mod.
2. Put this text in the file:

   ```yaml
   name: Checks

   on:
     push:
     pull_request:

   permissions:
     contents: read

   jobs:
     lint:
       name: Lint
       runs-on: ubuntu-latest
       steps:
         - name: Check out the repository
           uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
           with:
             persist-credentials: false

         - name: Find errors in the mod files
           uses: MainWriter/hoi4-modding-ci@<commit hash> # <version>
           with:
             command: lint

     format:
       name: Format
       runs-on: ubuntu-latest
       steps:
         - name: Check out the repository
           uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
           with:
             persist-credentials: false

         - name: Make sure that all files are formatted
           uses: MainWriter/hoi4-modding-ci@<commit hash> # <version>
           with:
             command: format
   ```

3. Replace `<commit hash>` and `<version>` with the values of the newest release.
   The [Releases page](https://github.com/MainWriter/hoi4-modding-ci/releases) shows them. Use the full commit hash.

GitHub then runs the checks after each push.
A green tick or a red cross adjacent to each commit shows the result.
To see the findings, open "Actions" on the GitHub website and select the run.

### Why the example uses a commit hash

A tag can move to a different commit. A commit hash cannot change.
Thus a hash makes sure that GitHub always runs the same code.

To get new releases, add the file `.github/dependabot.yml` to your mod:

```yaml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
```

Dependabot then opens a pull request when a new release is available. The pull request changes the hash and the version.

### The inputs of the Action

| Input | Value | Default |
| --- | --- | --- |
| `command` | `lint` or `format` | none, you must give it |
| `root` | The folder of the mod in the repository | `.` |
| `report-only` | `true` or `false` | `false` |

If your mod has many findings at the start, set `report-only: true`.
The step then shows the findings, but it does not fail.
Remove the line after you correct the findings.

## Run the checks on your computer

1. Install Python 3.11 or later from [python.org](https://www.python.org/downloads/).
2. Install the checks. Replace `<version>` with the newest version, for example `v0.1.0`:

   ```
   python -m pip install git+https://github.com/MainWriter/hoi4-modding-ci@<version>
   ```

3. Open a terminal in the folder of your mod.
4. Run one of these commands:

   ```
   hoi4ci lint
   hoi4ci format
   hoi4ci format --write
   ```

Before you commit a change, run `hoi4ci format --write`.

## The linter

The linter changes no file.
An error makes the check fail. A warning does not.
Each message shows the name of its rule in brackets.
[docs/rules.md](docs/rules.md) gives the list of the rules.

The linter does not know the commands of the game. It cannot find an incorrect trigger name or a missing picture.
To find these problems, use the CWTools extension in VS Code, and read the file `error.log` of the game.

| Exit code | Meaning |
| --- | --- |
| 0 | There are no errors. |
| 1 | There are one or more errors. |
| 2 | The folder does not exist, or the settings file is not correct. |

## The formatter

Without `--write`, the formatter shows the files that are not formatted. It changes nothing.
With `--write`, the formatter formats the files.

The formatter changes only spaces, tabs and line ends:

- Script files: one tab at the start of a line for each open brace.
- Text files: one space before a key. The encoding is UTF-8 with a byte order mark.
- All files: no space or tab at the end of a line.
- All files: Windows line ends, and one line end at the end of the file.

The formatter does not change the text between the first and the last visible character of a line.
It makes sure of this before it writes a file.

The formatter does not change these files:

- A script file that contains no text. Mods use such files to replace files of the game.
- A script file where the braces or the quotation marks do not agree. Correct the file first.
- A text file that is not valid UTF-8. Correct the file first.

The formatter replaces a file in one step. If it cannot write a file, the file stays as it was.

| Exit code | Meaning |
| --- | --- |
| 0 | All files are formatted, or `--write` formatted them. |
| 1 | Without `--write`: one or more files are not formatted. |
| 2 | There is an error: the folder does not exist, the folder contains no mod files, the settings file is not correct, or a write failed. |

## The files that the checks read

The checks read these folders of the mod:
`common`, `events`, `gfx`, `history`, `interface`, `localisation`, `map`, `music`, `portraits` and `tutorial`.

- Script files: `.txt`, `.gfx`, `.gui` and `.asset` files.
- Text files: `.yml` files in `localisation`.

They do not read these files, because the files are not script:

- `interface/credits.txt` and the files in `common/synchronized_dynamic_tokens`
- `map/buildings.txt`, `map/railways.txt`, `map/supply_nodes.txt`, `map/unitstacks.txt` and `map/weatherpositions.txt`

They read no other folders.

## Settings

To change the settings, make the file `hoi4ci.toml` in the folder of your mod.
All settings are optional. This example shows all settings with their default values:

```toml
[files]
folders = ["common", "events", "gfx", "history", "interface", "localisation", "map", "music", "portraits", "tutorial"]
script_types = ["txt", "gfx", "gui", "asset"]
exclude = []

[format]
line_end = "crlf"
text_indent = 1

[lint.rules]
```

| Setting | Meaning |
| --- | --- |
| `folders` | The folders that the checks read. |
| `script_types` | The file types that are script. Text files are always the `.yml` files in `localisation`. |
| `exclude` | More files that the checks do not read. A path can contain `*`. A path that ends with `/` is a folder. Example: `["common/my_table.txt", "history/old/"]` |
| `line_end` | `"crlf"` for Windows line ends or `"lf"` for Unix line ends. |
| `text_indent` | The number of spaces before a key in a text file: 0 to 8. |
| `[lint.rules]` | The level of a rule: `"error"`, `"warning"` or `"off"`. Example: `focus-unknown = "off"` |

A name that the checks do not know is an error. Thus a typing error in the file cannot hide.

## Versions

The versions follow [Semantic Versioning](https://semver.org/).
[release-please](https://github.com/googleapis/release-please) makes the releases from the commit messages.
[CHANGELOG.md](CHANGELOG.md) gives the changes of each version after the first release.

Before version 1.0.0, a change that is not compatible increases the second number.

## Help with the checks

You can report an incorrect finding, propose a rule or send a change.
[CONTRIBUTING.md](CONTRIBUTING.md) tells you how.

## AI use

An AI (Claude, an AI model of Anthropic) wrote the checks and the documents of this repository.

## Licence

Apache License 2.0. See [LICENSE](LICENSE).
