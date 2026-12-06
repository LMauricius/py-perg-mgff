# Agent skills

This folder is a Claude Code plugin named `pyperg`. It teaches an agent to write MGFF grammars and to generate output from them with `pyperg`.

| Skill | Loaded when |
| --- | --- |
| `mgff-writing` | Writing, editing or reviewing an `.mgff` file. |
| `pyperg-usage` | Installing or running `pyperg`, reading its errors, or choosing a backend. |
| `pyperg-kate` | Generating with `-g kate`. |
| `pyperg-textmate` | Generating with `-g textmate`. |
| `pyperg-antlr` | Generating with `-g antlr`. |
| `pyperg-regex` | Generating with `-g regex`. |

The backend skills stay out of the way until a grammar is generated for that backend, so writing a grammar costs only the context of the first two.

## Installing

The repository root is a plugin marketplace. In Claude Code:

```
/plugin marketplace add LMauricius/py-perg-mgff
/plugin install pyperg@py-perg
```

From a local checkout, pass its path instead: `/plugin marketplace add /path/to/py-perg-mgff`.

The skills expect `pyperg` itself to be installed (see the main [README](../README.md)).

## Other agents

Each skill is a plain `SKILL.md` file with YAML front matter, in `skills/<name>/`. Agents that read this format can use the folders directly; copy them into the agent's skills directory.
