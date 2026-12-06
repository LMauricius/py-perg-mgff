---
name: pyperg-usage
description: Install and run the `pyperg` command line tool (Py-PERG), which validates MGFF grammars and generates lexers, parsers and syntax highlighting from them. Covers installation, the `check`, `debug` and `generate` commands, reading its diagnostics, and choosing a generator backend. Use when running `pyperg` in any form, when a `.mgff` grammar should be validated or turned into output, or when asked which backend fits a goal. Load the matching `pyperg-<backend>` skill before generating with a specific backend.
---

# Using pyperg

`pyperg` reads one `.mgff` file and either reports on it or hands it to a generator backend. For the notation itself, use the `mgff-writing` skill.

## Installing

```sh
pip install "git+https://github.com/LMauricius/py-perg-mgff"   # released code
pip install -e ".[dev]"                                        # from a checkout
```

Python 3.11 or newer is required. If the `pyperg` script is not on `PATH` (for example, the package lives in a virtual environment that is not active), `python -m pyperg …` with that environment's interpreter is equivalent. In a checkout without an install, `PYTHONPATH=src python -m pyperg …` also works.

## Commands

```sh
pyperg check FILE                     # shape and line roles only; prints "ok, N macros, M targets"
pyperg debug FILE                     # the scopes, targets and macros the file defines
pyperg generate --list                # the installed backends
pyperg generate FILE -g BACKEND -o DIR
```

- `check` does **not** resolve names: an undefined call or a misspelled built-in passes it. Use it as a fast first pass only.
- `generate -g dump` resolves everything without backend constraints and writes the resolved grammar as text. It is the full validity check when no backend is targeted yet.
- `generate` defaults to `-g python`, which is not implemented. Always pass `-g`.
- `generate` prints every path it writes, one per line.

## Diagnostics

Every failure prints `file:line:column: error: message`, the source line, and carets under the culprit, then exits with status 1. Fix the first error and rerun; later errors may be consequences. Common messages:

| Message | Cause |
| --- | --- |
| `unknown name 'X'` | Nothing visible is called `X`, and it is not a valid character set. Often a multi-character literal (`if` instead of `i f`) or a space inside a choice or set. |
| `line starts with 'X', which names no role` | A body continued on a new line without `/`, `\|` or a group, or `#` glued to the comment text. |
| `unterminated group opened here` | An unbalanced `(`, often inside a comment. Escape it as `\(`. |
| `unknown escape \X` | The escape set is closed. See `mgff-writing`. |
| `two groups in one item must be separated by text` | `(a)(b)`; put a space between the items. |
| `mixes \`\|\` and \`/\`` | One macro uses both alternative markers. |

## Choosing a backend

| Goal | Backend | Skill to load first |
| --- | --- | --- |
| Syntax highlighting in Kate, KWrite, KDevelop or pandoc | `kate` | `pyperg-kate` |
| Syntax highlighting in VS Code, Sublime, Zed, shiki | `textmate` | `pyperg-textmate` |
| A real lexer and parser (any ANTLR target language) | `antlr` | `pyperg-antlr` |
| One regular expression | `regex` | `pyperg-regex` |
| Inspect the resolved grammar | `dump` | none |

Each backend reads a different subset of attributes and imposes its own structure (which targets exist, which macro starts the grammar). A grammar written for one backend rarely generates unchanged with another, so load the backend's skill **before** writing or adapting the grammar, not after the first error.

Unknown attributes are passed over silently by every backend, so a misspelled attribute produces no error. Read the backend's skill for the exact attribute names.
