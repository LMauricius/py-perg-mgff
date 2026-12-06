---
name: pyperg-textmate
description: Structure an MGFF grammar for `pyperg generate -g textmate`, which writes a TextMate grammar packaged as a VS Code extension (also usable by Sublime Text, Zed and shiki). Covers the required phases and `File` start macros, `style` to scope-name mapping, bracket and comment configuration, manifest attributes, and the one-line-at-a-time limits. Use only when generating, or preparing a grammar to generate, with the textmate backend.
---

# The textmate backend

```sh
pyperg generate grammar.mgff -g textmate -o out/
code --extensionDevelopmentPath=$PWD/out sample.toy    # try it without installing
```

Output is a working VS Code extension:

```
out/package.json
out/language-configuration.json
out/syntaxes/<Name>.tmLanguage.json
```

## Same machine as Kate

The structure is identical to the `kate` backend: a phase chain ending at **`Parse`**, every phase starting at **`File`**, the first phase listing tokens in try order, and `Parse` naming every token it wants coloured (whitespace and comments included). The attributes `style`, `class`, `autoclass` and `push` mean the same thing. If the `pyperg-kate` skill is available, its *Required structure*, *The first phase* and *The last phase* sections apply unchanged; one grammar can generate both.

In short:

```mgff
> name(Toy) extensions(*.toy) lineComment(#)

t Lex (
    d Keyword = i f
              | e l s e
              > class(Keyword) style(Keyword) push(tokens)
    d Ident   = Letter ( Letter|Decimal_Number|_ )*
              > class(Ident) style(Variable) push(tokens)
    d Space   = ( \_|\t )+
              > class(Space) style(Normal) push(tokens)
    d File    = ( (Space)/(Keyword)/(Ident) )*
)

t Parse (
    > post(Lex) over(tokens)
    d File = ( (Space)/(Keyword)/(Ident) )*
)
```

## Scope names

`style` picks the scope prefix; further arguments and classes become extra segments; the language id ends the path. `style(Float Literal)` gives `constant.numeric.float.literal.toy`. `style(Normal)` gives no scope at all, which is right for whitespace and punctuation.

| `style` | Scope prefix | `style` | Scope prefix |
| --- | --- | --- | --- |
| `Keyword` | `keyword` | `DataType` | `storage.type` |
| `ControlFlow` | `keyword.control` | `DecVal` | `constant.numeric.integer` |
| `Operator` | `keyword.operator` | `Float` | `constant.numeric.float` |
| `Function` | `entity.name.function` | `BaseN` | `constant.numeric.other` |
| `Variable` | `variable.other` | `Constant` | `constant.language` |
| `BuiltIn` | `support.function.builtin` | `Comment` | `comment` |
| `String` | `string.quoted.double` | `Documentation` | `comment.block.documentation` |
| `Char` | `string.quoted.single` | `Annotation` | `entity.name.function.decorator` |
| `SpecialChar` | `constant.character.escape` | `Import` | `keyword.control.import` |
| `Preprocessor` | `meta.preprocessor` | `Error` | `invalid.illegal.error` |

The remaining Kate default styles are accepted too; the full table is in `Docs/textmate-generator.md`.

A production whose alternatives are all plain words is wrapped in `\b…\b`, so `if` does not match inside `iffy`.

## Editor configuration

- **Brackets** (folding, matching, auto-closing) come from the bracketing `Parse` productions, such as `\( Expr \)`. Writing `Parse` is what produces them.
- **Comment toggling** is never guessed. Declare it at file level: `> lineComment(#) blockComment(#{ #})`.

### Manifest attributes (file-level `>` lines)

| Attribute | Default |
| --- | --- |
| `name` | The file name in Pascal case. |
| `id` | `name` split into words, lower case, joined with `-`. Ends every scope name. |
| `scope` | `source.<id>`; use `text.<id>` for markup languages. |
| `extensions` | `*.<id>`, written as globs. |
| `version` | `0.0.1`; `1` is padded to `1.0.0`. |
| `description` | `<name> language support.` |
| `mimetype`, `publisher`, `license`, `lineComment`, `blockComment` | Left out. |

Kate-only attributes (`section`, `kateversion`, `priority`, deliminators) are ignored, so one header can serve both backends.

## Limitations

- **A token cannot span lines.** A multi-line construct must be a `Parse` production that opens and closes with fixed characters (it becomes `begin`/`end`).
- No recursive tokens; nesting belongs to `Parse`.
- A token that can match the empty string is dropped with a note on standard error.
- `|` is ordered longest fixed option first: exact for fixed-length options, approximate otherwise.
- No case-insensitive matching; `skip` has no meaning.
