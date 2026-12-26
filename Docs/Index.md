# Index

This page maps the source tree: what each package is for, which helpers it
holds, and where a new piece of code belongs. Paths are relative to
`src/pyperg/`.

The documents beside this one:

| Document                                         | Covers                                     |
| ------------------------------------------------ | ------------------------------------------ |
| [mgff-specification.md](mgff-specification.md)   | The MGFF notation, Parts 1 to 3            |
| [writing-a-generator.md](writing-a-generator.md) | How to implement and register a backend    |
| `<name>-generator.md`                            | What one backend expects and what it reads |

---

## The pipeline

Data flows one way. Each stage imports only from the stages before it, and the
front end (`mgff`) never imports from `generators`.

```mermaid
flowchart LR
  S["source text"] --> I["mgff.itemizing"]
  I --> P["mgff.semantics"]
  P --> Y["mgff.systems"]
  P --> G["generators"]
  Y --> G
  C["mgff.common"] --> Y
  D["diagnostics"] -.-> I & P & Y & G
```

| Package          | Specification | Produces                                                   |
| ---------------- | ------------- | ---------------------------------------------------------- |
| `mgff.itemizing` | Part 1        | `Document`, `Line`, `Item`, `Group`: text with no meaning  |
| `mgff.semantics` | Part 2        | `Scope`, `TargetScope`, `MacroSource`, `MacroDefinition`   |
| `mgff.systems`   | Part 3        | `Attributes`, rule trees, the `GrammarModel`               |
| `mgff.common`    | none          | The shared vocabulary: grouping, repetition, character sets |
| `generators`     | none          | Backends, and the helpers they share                       |
| `diagnostics`    | none          | Errors, spans, and how they are reported                   |
| `cli`            | none          | The `pyperg` command and its subcommands                   |

---

## The front end (`mgff`)

### `mgff.itemizing`

| Module        | Holds                                                                    |
| ------------- | ------------------------------------------------------------------------ |
| `itemizer.py` | `itemize(source)`, `itemize_text(text, name)`                            |
| `cst.py`      | The node types; `signature_of`, `render_item`; `Group.items()`          |
| `escapes.py`  | `read_escape`, and `escape_character` for spelling a character as MGFF   |

### `mgff.semantics`

| Module          | Holds                                                                  |
| --------------- | ---------------------------------------------------------------------- |
| `parser.py`     | `parse(document, factory)`: lines into the `Scope` tree                |
| `scope.py`      | `Scope`, `TargetScope`, `MacroSource`; lookup and `walk`               |
| `macros.py`     | `MacroDefinition`, `ScopeLookupPoint`, the `Macro` union               |
| `shapes.py`     | `MacroShape`: which calls a macro answers to                           |
| `signatures.py` | `make_shape`, `NAME_CHARACTER`, and the shape of a `d` definition      |
| `expand.py`     | Substituting arguments into a parametrized macro                       |

### `mgff.systems`

Import from the package itself (`from pyperg.mgff.systems import …`); it
re-exports everything a backend needs, including `parse`.

| Module          | Holds                                                                  |
| --------------- | ---------------------------------------------------------------------- |
| `attributes.py` | `Attributes`, `AttributeItems`, `collect_attributes`, `collect_scope_attributes` |
| `context.py`    | `CallContext`, what every `produce_call` receives first                |
| `reading.py`    | `RuleReader`, `rule_tree_factory`, `rule_of_alternatives`              |
| `grammar.py`    | `GrammarModel`, `GrammarTarget`, `Production`, `resolveGrammar`, `rule_finder` |

`reading.py` knows no model. `grammar.py` is one model built on it, shaped for
generating matchers phase by phase.

### `mgff.common`

The constructs a rule-tree backend starts with. One file per family, each
holding the shape and its meaning together.

| Module          | Holds                                                                  |
| --------------- | ---------------------------------------------------------------------- |
| `rules.py`      | The rule node kinds: `Sequence`, `Repetition`, `Choice`, `Reference`, `MacroCall` |
| `order.py`      | `rule_tree_macro_order`: the ordered list of macros an item is read through |
| `grouping.py`   | `SUBGROUP`, `REPETITION`, `CHOICE`                                     |
| `characters.py` | `CHARACTER_SET`, `CHARACTER`, `character_set_matched_by`              |
| `charset.py`    | `CharacterSet`, `CharacterSetPart`, parsing text as a set              |
| `categories.py` | The Unicode category names a set may use                               |

---

## Backends (`generators`)

| Path          | Holds                                                                    |
| ------------- | ------------------------------------------------------------------------ |
| `base.py`     | `Generator`: the contract every backend implements                       |
| `registry.py` | Discovery through entry points; `BUILTIN_GENERATORS`                     |
| `<name>/`     | One package per backend: `antlr`, `dump`, `html`, `kate`, `python`, `regex`, `textmate` |
| `utils/`      | The helpers backends share, described below                              |

A backend's own package holds what only that backend needs. `kate/` and
`textmate/` spell the same highlighting machine, so their packages contain the
spelling and nothing about how the machine is derived.

---

## Shared helpers (`generators.utils`)

The helpers are grouped by **how much of a grammar they need to know**, least
first. A module may import from its own group and from the groups above it,
never from one below. A backend takes any subset.

```mermaid
flowchart TD
  T["text: nothing"] --> A["attributes: Attributes"]
  A --> R["rules: rule trees and a FindRule"]
  R --> M["model: the GrammarModel"]
```

Nothing is re-exported from `utils` or its groups. Import from the module that
defines the helper, so the import line says which layer you depend on.

### `utils.text`: no grammar at all

| Module        | Holds                                                                    |
| ------------- | ------------------------------------------------------------------------ |
| `emit.py`     | `Emitter`: an indent-aware line writer                                   |
| `xmlwrite.py` | `Element`, `escape_text`, `escape_attribute`                             |
| `naming.py`   | `safe_identifier`, `safe_file_name`, `pascal_case`, `snake_case`, `words_of`, `NameAllocator` |
| `words.py`    | `is_word_character`, `is_word`, `is_word_bounded`                        |
| `output.py`   | `GeneratedFiles`, `write_files`, `path_inside`                           |

### `utils.attributes`: `Attributes` only

Every reader takes the attributes and the name of whatever carries them, never
a `Production`, so attributes read from a `d` line work the same way.

| Module        | Holds                                                                    |
| ------------- | ------------------------------------------------------------------------ |
| `settings.py` | `setting_value`, `setting_values`, `language_name`                       |
| `styles.py`   | `styles_of`, `HIGHLIGHT_STYLES`, `FALLBACK_STYLE`, `canonical_style`     |
| `classes.py`  | `match_classes_of`                                                       |
| `streams.py`  | `stored_field_of`, `pushed_list_names_of`                                |

### `utils.rules`: rule trees and a `FindRule`

A `FindRule` maps a name to the rule it stands for, or to `None`. Over a model,
`mgff.systems.rule_finder(productions)` builds one.

| Module     | Holds                                                                       |
| ---------- | --------------------------------------------------------------------------- |
| `walk.py`  | `FindRule`, `walk_rule_tree`, `rewrite_rule_tree`, `referenced_production_names`, `distinct_referenced_names`, `can_match_empty`, `top_level_parts`, `single_character`, `literal_of`, `merge_adjacent_literals` |
| `graph.py` | `production_call_graph`, `productions_reachable_from`, `mutually_recursive_groups`, `recursive_names`, `callees_before_callers` |
| `regex.py` | `regex_of`, `character_class`, `escape_character`, `joined_in_sequence`, `joined_as_alternatives`, `parenthesized_if_needed` |

### `utils.model`: the `GrammarModel`

Only useful to a backend that resolves through `resolveGrammar`.

| Module         | Holds                                                                      |
| -------------- | -------------------------------------------------------------------------- |
| `highlight.py` | `START_PRODUCTION`, `start_production_of`, `token_names_in_order`          |
| `pipeline.py`  | The chain of phases (`post`, `over`): `target_stage_chain_of`, `rewrite_terminals_as_calls`, `all_productions_of_chain` |
| `machine/`     | The pushdown machine both highlighting backends spell                      |

The `machine` package splits into four parts, each usable on its own:

| Module        | Holds                                                                     |
| ------------- | ------------------------------------------------------------------------- |
| `types.py`    | `Machine`, `Context`, `ContextRule`, `Match`, `STAY`, `POP`               |
| `lines.py`    | `LineSplitter`: a rule tree read as lines; needs only a `FindRule`        |
| `classify.py` | `Classifier`: each production as `SPAN`, `TOKEN` or `INLINE`              |
| `build.py`    | `MachineBuilder`: the three above put together                            |

---

## Where new code belongs

Ask what the code needs to know, and put it in the lowest layer that has it.

| The code needs…                                      | Put it in                         |
| ---------------------------------------------------- | --------------------------------- |
| Only text, names or paths                            | `generators/utils/text/`          |
| The meaning of an attribute, shared by two backends  | `generators/utils/attributes/`    |
| Rule trees, following references by name             | `generators/utils/rules/`         |
| Targets, productions or phases of the model          | `generators/utils/model/`         |
| Anything only one backend uses                       | that backend's own package        |
| A construct every backend should understand          | `mgff/common/`, and `order.py`    |
| A different way of filing rules than `GrammarModel`  | a `RuleReader` subclass           |
| A new rule of the notation itself                    | `mgff/itemizing/` or `mgff/semantics/`, and the specification |

A helper starts in the backend that needs it. It moves into `utils` once a
second backend needs the same thing, and then into the lowest layer that can
hold it.

---

## Errors (`diagnostics`)

| Module        | Holds                                                                     |
| ------------- | ------------------------------------------------------------------------- |
| `errors.py`   | `PyPergError`; `SourceError` and its `ItemizationError`, `GrammarSyntaxError`, `SemanticError`; `GeneratorError` |
| `span.py`     | `Position`, `Span`                                                        |
| `source.py`   | `SourceFile`: the text, and quoting a span from it                        |
| `reporter.py` | `format_error`, `print_error`                                             |

A backend raises `GeneratorError`. Errors about the grammar's text carry a
`Span` and are raised by the front end.

---

## Tests and examples

| Path                     | Holds                                                     |
| ------------------------ | --------------------------------------------------------- |
| `tests/test_<name>.py`   | One module per backend, and one per front-end stage       |
| `tests/fixtures/*.mgff`  | One grammar per backend                                   |
| `examples/mgff.mgff`     | MGFF described in itself                                  |
