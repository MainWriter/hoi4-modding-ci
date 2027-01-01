# How to help

## Report a problem

Open an issue and select a form:

- **Incorrect finding**: the linter shows a finding for a correct file, or the formatter changes a file incorrectly.
- **New rule**: you know an error that the linter does not find.

Give the smallest piece of script that shows the problem.

## Send a change

1. Make a fork of the repository and a branch for your change.
2. Make the change. Add a test for it.
3. Run the tests:

   ```
   python -m unittest discover -s tests -t .
   ```

4. Open a pull request. GitHub runs the tests on Linux and on Windows.

The tools use only the standard library of Python 3.11. Do not add a package.

## Commit messages

release-please makes the version number from the commit messages.
Thus each commit message must follow [Conventional Commits](https://www.conventionalcommits.org/):

| Message | Effect on the version |
| --- | --- |
| `fix: ...` | The third number increases. |
| `feat: ...` | The second number increases. |
| `feat!: ...` or `fix!: ...` | The change is not compatible. Before version 1.0.0, the second number increases. |
| `docs: ...`, `test: ...`, `ci: ...`, `chore: ...`, `refactor: ...` | No release. |

Put one topic in each commit. Write short sentences.

A change is not compatible if a mod that passed the checks can fail after it.
Examples: a new rule with the level "error", or a change of the format.

## Add a rule to the linter

1. Add the rule to `RULES` in `hoi4ci/rules.py`: a name, a level and one line of text.
   Give a new rule the level `warning`, unless the game always fails on the problem.
2. Add the row for the rule to `docs/rules.md`. A test makes sure that the two lists agree.
3. Find the problem in `hoi4ci/lint.py` and call `self.report(file, line, "rule-name", message)`.
   The message must tell the modder what is incorrect and where.
4. Add tests to `tests/test_lint.py`: one for a file with the problem, and one for a correct file that looks similar.
5. If the rule fits, add an example to `tests/samples/bad-mod` and to the list in `tests/test_samples.py`.

The linter must not change a file, and it must not need the files of the game.

## The sample mods

`tests/samples` contains three small mods. The workflow of this repository runs the Action on them.
The files need their exact bytes, which includes the line ends.
The file `.gitattributes` tells Git not to change them. Make sure that your editor also does not change them.

## AI use

You can use an AI for your change. If you do, say so in the pull request.
