# Writing a generator

A generator (also called a backend) turns a grammar into output files. Py-PERG
ships several, and every one of them is built the same way, from the same
parts. This guide walks through those parts in the order you will need them.

For a map of where each helper lives, see [Index.md](Index.md).

---

## The contract

A generator is a subclass of `pyperg.generators.base.Generator`. It has a name,
a one-line description, and one method to implement.

```python
class Generator(ABC):
    name: str = ""
    description: str = ""

    @abstractmethod
    def files(self, fileScope: Scope, name: str) -> GeneratedFiles: ...

    def generate(self, fileScope: Scope, name: str, out_dir: Path) -> list[Path]: ...
    def extra_macros(self) -> list[MacroDefinition]: ...
    def macros(self) -> list[Macro]: ...
```

**`files`** receives the parsed grammar and the grammar's name (normally the
path of the source file). It returns a mapping from each file's path, relative
to the output directory, to the file's whole text. It never touches the file
system.

**`generate`** is already implemented. It calls `files` and writes the result
through `utils.text.output.write_files`, which refuses any path that would land
outside the output directory and checks every path before writing the first
file. A grammar is untrusted input and its own names often reach file names, so
this check is made once, here, for every backend. Override `generate` only when
the output cannot be described as text.

**`extra_macros`** and **`macros`** concern the constructs a grammar may use;
they are covered in [Adding constructs of your own](#adding-constructs-of-your-own).

Generators are created without arguments, and nothing should be kept on the
instance between two calls of `files`.

```mermaid
flowchart LR
  A[".mgff source"] --> B["itemize"]
  B --> C["parse: Scope tree"]
  C --> D["Generator.files"]
  D -. "if wanted" .-> E["resolveGrammar: GrammarModel"]
  E --> D
  D --> F["{path: text}"]
  F --> G["Generator.generate: write_files"]
```

---

## A first generator

The following backend writes one text file listing every production of every
target, with the productions each one calls and the styles it asks for.

```python
from pyperg.generators.base import Generator
from pyperg.generators.utils.attributes.settings import language_name
from pyperg.generators.utils.attributes.styles import styles_of
from pyperg.generators.utils.rules.walk import distinct_referenced_names
from pyperg.generators.utils.text.emit import Emitter
from pyperg.generators.utils.text.naming import safe_file_name
from pyperg.generators.utils.text.output import GeneratedFiles
from pyperg.mgff.semantics.scope import Scope
from pyperg.mgff.systems import resolveGrammar


class OutlineGenerator(Generator):
    """Writes one text file listing every production and what it calls."""

    name = "outline"
    description = "list every production and the productions it calls"

    def files(self, fileScope: Scope, name: str) -> GeneratedFiles:
        model = resolveGrammar(fileScope, name, self.macros())
        title = language_name(model.attributes, model.name)

        out = Emitter()
        out.write_line(f"grammar {title}")
        for target in [model.globals, *model.targets]:
            with out.indented():
                out.write_line(f"target {target.name or '(file)'}")
                with out.indented():
                    for production in target.productions.values():
                        styles = styles_of(production.attributes, production.name)
                        calls = distinct_referenced_names(production.rule)
                        out.write_line(
                            f"{production.name} -> {', '.join(calls) or '(nothing)'}"
                            + (f"  [{' '.join(styles)}]" if styles else "")
                        )
        return {f"{safe_file_name(title)}.outline.txt": out.render()}
```

Each import line tells you how much of the grammar the helper depends on. That
is deliberate, and [Index.md](Index.md) explains the layers.

---

## Registering it

Generators are discovered through the `pyperg.generators` entry-point group.

**In a separate package**, declare the entry point in that package's own
`pyproject.toml` and install it. Nothing in Py-PERG needs to change.

```toml
[project.entry-points."pyperg.generators"]
outline = "mypackage.outline:OutlineGenerator"
```

**Inside this repository**, a backend gets its own package under
`src/pyperg/generators/<name>/`, whose `__init__.py` exports the class. Register
it in two places, which must stay in sync:

1. `pyproject.toml`, under `[project.entry-points."pyperg.generators"]`.
2. `BUILTIN_GENERATORS` in `src/pyperg/generators/registry.py`. This list is
   what an uninstalled checkout falls back on.

An installed entry point wins over a built-in of the same name, so a package may
replace a shipped backend. After registering, `pyperg generate --list` shows the
new name and its description.

---

## Choosing how deep to read the grammar

`files` receives the grammar as it was written: the file's `Scope`, from
specification Part 2. How far to read it is the backend's decision, and there
are three usual depths.

### As written

`Scope.walk()` yields every scope once, parents first. `Scope.own_sources()` and
`Scope.own_subscopes()` give the `d` lines and prefix scopes written directly in
a scope, without the copies a prefix scope hands up to its parent. Each
`MacroSource` keeps its head, its alternatives as items, and its attribute
lines, untouched. `mgff.systems.collect_attributes(source)` reads those lines.

Nothing is expanded at this depth, so a macro carrying parameters is still a
macro. A documentation backend wants exactly that; the `html` backend reads this
way and never resolves.

### Resolved into the `GrammarModel`

`resolveGrammar(fileScope, name, self.macros())` gives the model most matching
backends want:

- `model.targets` holds one `GrammarTarget` per `t` scope, in written order.
- `model.globals` holds the macros written outside every target, resolved as a
  target with an empty name. A grammar without targets lives entirely here.
- `model.attributes` holds the file's own `>` lines.
- `target.productions` maps each name to a `Production`, whose `rule` is the
  production's alternatives as one rule tree. `origin` names the target the
  macro was written in.

Every macro call is already read into a rule tree, and every macro carrying
parameters is already expanded where it was called. A later target may call the
productions of an earlier one, and such productions are copied into its table.

Resolve your own model in each call of `files`. Some helpers rewrite a model in
place (`utils.model.pipeline.rewrite_terminals_as_calls`), so a model must not
be shared between backends or between calls.

### Your own model

`GrammarModel` is shaped for generating matchers phase by phase, and it is only
one possible reading. To file rules differently, subclass
`mgff.systems.RuleReader`. The reader does the generic work (matching items
against the macro order, expanding parametrized macros) and leaves two
decisions to you:

- `link(source)` says what a call of a definition *without* parameters becomes.
  The `GrammarModel` answers with a `Reference` to a filed production.
- `find_definition(signature, scope)` says which definitions are visible. The
  default is the scope chain, which is all MGFF promises.

This reader inlines every call, which suits a grammar without recursion:

```python
from pyperg.diagnostics.errors import GeneratorError
from pyperg.mgff.common.rules import Rule
from pyperg.mgff.semantics.scope import MacroSource
from pyperg.mgff.systems import RuleReader, rule_of_alternatives


class InliningReader(RuleReader):
    """Reads every call in place, so the result names nothing."""

    def __init__(self, macros) -> None:
        super().__init__(macros)
        self.reading: set[MacroSource] = set()

    def link(self, source: MacroSource) -> Rule:
        if source in self.reading:
            raise GeneratorError(f"{source.name!r} reaches itself")
        self.reading.add(source)
        try:
            alternatives = [
                self.rule_for_items(option, source.scope) for option in source.options
            ]
        finally:
            self.reading.discard(source)
        return rule_of_alternatives(alternatives, source.choice_symbol)
```

Read with `InliningReader(self.macros()).rule_for_items(items, scope)`.

---

## Reading rule trees

A rule tree is built from five node kinds, all in `mgff.common.rules`:

| Node         | Meaning                                                         |
| ------------ | --------------------------------------------------------------- |
| `Sequence`   | Items matched one after another. An empty one matches nothing.  |
| `Repetition` | A body matched between `minimum` and `maximum` times.           |
| `Choice`     | One of several options. `/` is first-wins, `|` is longest-wins. |
| `Reference`  | A call on another production, by name.                          |
| `MacroCall`  | A call kept as written, for the macro that built it to read.    |

Character sets and single characters arrive as `MacroCall` nodes.
`mgff.common.character_set_matched_by(node)` returns the `CharacterSet` such a
node matches, or `None` for any other node.

Most questions about a tree are already answered in `utils.rules.walk`:
traversal (`walk_rule_tree`), rewriting (`rewrite_rule_tree`), nullability
(`can_match_empty`), fixed strings (`literal_of`, `merge_adjacent_literals`).
`utils.rules.graph` handles reachability, recursion and emission order, and
`utils.rules.regex` turns a tree into a PCRE pattern.

None of these helpers know about productions. Where one has to follow a
`Reference`, it asks for a **`FindRule`**: a function from a name to the rule
it stands for, or `None`. Over a model, build one with
`mgff.systems.rule_finder(target.productions)`. It reads the table at call time,
so a production rewritten later is seen as it now is.

---

## Reading attributes

Attributes arrive as `Attributes`, a plain `dict[str, AttributeItems]` mapping
each name to every item written for it. An attribute is kept as an ordinary
item, exactly as written, so it can be read in either of two ways.

- **As words.** `texts` flattens the arguments of every occurrence into text,
  which is all most attributes need. `> token class(Keyword Control)` gives
  `attributes["token"].texts == []` and
  `attributes["class"].texts == ["Keyword", "Control"]`. `arguments` gives the
  same flattening as items.
- **As a call.** Each element is the whole item, groups included. Read it like
  any other call: `item.groups`, and `Group.items()` for the items of one group
  regardless of its line breaks.

Occurrences accumulate in the order they were written, repeats included: an
attribute written twice (or spliced in twice from named lists) appears twice.

MGFF gives no attribute a meaning. The ones several backends agree on are read
by `utils.attributes`:

| Attribute                  | Reader                               | Module     |
| -------------------------- | ------------------------------------ | ---------- |
| `name(…)`, any setting     | `language_name`, `setting_value(s)`  | `settings` |
| `style(…)`                 | `styles_of`                          | `styles`   |
| `class(…)`, `autoclass`    | `match_classes_of`                   | `classes`  |
| `store(…)`, `push(…)`      | `stored_field_of`, `pushed_list_names_of` | `streams` |

Every reader takes the attributes and the name of whatever carries them, used
only in messages. A resolved production is read as
`styles_of(production.attributes, production.name)`, and a `d` line read as
written as `styles_of(collect_attributes(source), source.name)`.

An attribute only your backend understands needs no helper: look it up in the
dictionary. If a second backend later wants the same meaning, move the reader
into `utils.attributes` then.

---

## Adding constructs of your own

MGFF itself defines no constructs. Even `( R )+` means repetition only because
the ordered list of macros says so (`mgff.common.order.rule_tree_macro_order`).
A backend may add to that list by overriding `extra_macros`. Its definitions go
into one band above every name the grammar defines, so a grammar can never hide
them, and a backend can never silently take a name the grammar wanted.

A definition is a **shape** and a **produce_call**:

```python
import re

from pyperg.mgff.common.rules import MacroCall, Rule
from pyperg.mgff.itemizing.cst import Item
from pyperg.mgff.semantics.macros import MacroDefinition
from pyperg.mgff.semantics.signatures import NAME_CHARACTER, make_shape
from pyperg.mgff.systems import CallContext


def capture_arguments(item: Item, match: re.Match[str]) -> dict[str, object]:
    """What a call carries; the keys are the produce_call's parameter names."""
    return {"item": item, "name": match["name"], "body": item.groups[0]}


def produce_capture(context: CallContext, item: Item, name: str, body: Rule) -> Rule:
    return MacroCall(macro=CAPTURE, item=item, arguments=[body])


#: `name:(rule)`, a group carrying a name.
CAPTURE = MacroDefinition(
    shape=make_shape("capture", rf"(?P<name>{NAME_CHARACTER}*):\(\)", capture_arguments),
    produce_call=produce_capture,
)


class MyGenerator(Generator):
    def extra_macros(self) -> list[MacroDefinition]:
        return [CAPTURE]
```

A few rules make this work:

- **The pattern is matched against the item's signature**, which is its text
  with every group emptied. `number:( ( Digit )+ )` is matched as `number:()`.
- **A group reaches `produce_call` already read as a rule.** Above, `body`
  arrives as the `Repetition`, not as the group's items.
- **Returning `None` declines the call**, and the item moves on to the next
  macro in the order. This is how `9-0` fails as a character set and is then
  read as a name.
- **Identify your nodes by identity.** Check `node.macro is CAPTURE` when
  reading the tree back. Names may collide between backends; objects cannot.

Remember to pass `self.macros()`, not `rule_tree_macro_order()`, to
`resolveGrammar`, or your definitions will not be in force.

---

## Reporting problems

Raise `pyperg.diagnostics.errors.GeneratorError` when the grammar uses something
your output cannot express. The command line catches it, prints the message
and exits with status 1. A good message names the production at fault, says why
it cannot be generated, and shows what to write instead.

```python
raise GeneratorError(
    f"`push` on {name!r} has no meaning in one expression, which "
    "matches once and produces one result; use `store` instead"
)
```

Errors about the grammar's text itself (an unknown name, a malformed line) are
raised earlier, while parsing and resolving, and carry a source span.

---

## Testing

Because `files` touches no file system, most tests need no temporary directory.

```python
from pyperg.mgff.itemizing.itemizer import itemize_text
from pyperg.mgff.systems import parse, rule_tree_factory


def files_of(text: str) -> dict[str, str]:
    fileScope = parse(itemize_text(text, "<test>"), rule_tree_factory)
    return dict(OutlineGenerator().files(fileScope, "<test>"))


def test_a_production_lists_what_it_calls():
    out = files_of("d A = B\nd B = b\n")
    assert "A -> B" in out["Test.outline.txt"]
```

By convention, each backend has a fixture grammar in `tests/fixtures/` and a
test module `tests/test_<name>.py`. One test through `generate` and a temporary
directory is enough to check the file names.

---

## Before you finish

- `name` and `description` are set, and `pyperg generate --list` shows them.
- The backend is registered in `pyproject.toml` and in `BUILTIN_GENERATORS`.
- `files` resolves its own model, if it needs one, with `self.macros()`.
- Every file name built from the grammar passes through `safe_file_name` or
  `safe_identifier`, so it stays readable as well as safe.
- Every construct the backend cannot express raises a `GeneratorError`.
- A document `Docs/<name>-generator.md` describes what the backend expects of a
  grammar and which attributes it reads.
