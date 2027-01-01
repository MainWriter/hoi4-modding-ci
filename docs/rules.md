# The rules of the linter

Each message of the linter shows the name of its rule in brackets.
An error makes the check fail. A warning does not.

| Rule | Problem | Level |
| --- | --- | --- |
| `brace-open` | A block has no closing brace. | error |
| `brace-close` | A closing brace has no opening brace. | error |
| `quote-open` | A quotation mark has no closing quotation mark on its line. | error |
| `stray-text` | Text is not in a block. Example: a letter at the top of a file. | error |
| `no-value` | `name =` has no value, or has two operators. The linter continues with the next pair. | error |
| `no-name` | `=` has no name before it. | error |
| `event-id-form` | An event ID does not have the form `namespace.number`. | error |
| `event-twice` | An event has two definitions. | error |
| `event-no-id` | An event in the `events` folder has no `id` line. | error |
| `event-two-ids` | An event in the `events` folder has two `id` lines. | error |
| `namespace-missing` | No file contains `add_namespace` for the namespace of an event. | error |
| `namespace-other-file` | The `add_namespace` line for an event is in a different file. | warning |
| `focus-twice` | A focus has two definitions. | error |
| `focus-no-id` | A focus has no `id` line. | error |
| `focus-two-ids` | A focus has two `id` lines. | error |
| `focus-unknown` | `prerequisite`, `mutually_exclusive` or `relative_position_id` gives a focus that the mod does not define. | warning |
| `text-no-bom` | A text file has no byte order mark. | error |
| `text-not-utf8` | A line of a text file is not valid UTF-8. The message gives the first such line. | error |
| `text-file-name` | The name of a text file does not end with `_l_<language>.yml`. | error |
| `text-language` | The language line and the file name give different languages. | error |
| `text-no-language` | A text file has no `l_<language>:` line. | error |
| `text-before-language` | A text file has an `l_<language>:` line, but there is text before it. | error |
| `text-line-form` | A text line does not have the form `key: "text"`. This rule also finds the markers of a merge conflict. | error |
| `text-key-twice` | A text key has two definitions. The linter counts the files in a `replace` folder as a different group. | error |
| `descriptor-missing` | `descriptor.mod` is missing. | error |
| `descriptor-field` | `descriptor.mod` has no `name=` line or no `supported_version=` line, or the value is empty. | error |
| `file-unreadable` | The linter cannot read a file or a folder. It continues with the other files. | error |
| `no-files` | The linter found no script files and no text files. The folder is possibly incorrect. | error |

## How to change the level of a rule

A mod can change the level of a rule in its settings file `hoi4ci.toml`:

```toml
[lint.rules]
focus-unknown = "off"
text-key-twice = "warning"
namespace-other-file = "error"
```

- `"error"`: a finding makes the check fail.
- `"warning"`: the linter shows the finding, and the check does not fail.
- `"off"`: the linter does not show the finding.

## Notes

The linter searches for text keys with two definitions only in files where the language is sure.
A file has no sure language if it has no `l_<language>:` line, or if that line and the file name give different languages.
Text above the `l_<language>:` line is also not in the search.

A focus or an event of the game is not an error. `focus-unknown` is a warning for this reason.

For `descriptor-field`, a line in a comment or in a block does not count.

The linter does not know the commands of the game. It cannot find an incorrect trigger name or a missing picture.
To find these problems, use the CWTools extension in VS Code, and read the file `error.log` of the game.
