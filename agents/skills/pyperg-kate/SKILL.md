---
name: pyperg-kate
description: Structure an MGFF grammar for `pyperg generate -g kate`, which writes a KDE syntax highlighting definition (XML for Kate, KWrite, KDevelop and pandoc). Covers the required phases and `File` start macros, the `style`, `class` and `autoclass` attributes, language metadata attributes, and what Kate can and cannot express. Use only when generating, or preparing a grammar to generate, with the kate backend.
---

# The kate backend

```sh
pyperg generate grammar.mgff -g kate -o out/    # writes out/<Name>.xml
```

Install the result with `cp out/Name.xml ~/.local/share/org.kde.syntax-highlighting/syntax/`, or use it in pandoc with `--syntax-definition out/Name.xml`.

Kate and TextMate share one highlighting machine. Everything below also holds for the `textmate` backend, apart from the sections on output and metadata.

## Required structure

- The phase chain must **end at a target named `Parse`**. Every phase starts at a macro named **`File`**.
- The usual layout is a first phase (conventionally `Lex`) that reads text and produces tokens, and `Parse` reading them:

```mgff
> name(Toy) section(Sources) extensions(*.toy)

t Lex (
    d Digit  = 0-9
    d Number = ( Digit )+
             > class(Number) style(DecVal) push(tokens)
    d Space  = ( \_|\t )+
             > class(Space) style(Normal) push(tokens)
    d LParen = \(
             > class(\() style(Normal) push(tokens)
    d RParen = \)
             > class(\)) style(Normal) push(tokens)

    # The order tokens are tried in. First match wins.
    d File = ( (Space)/(Number)/(LParen)/(RParen) )*
)

t Parse (
    > post(Lex) over(tokens)

    d Atom = Number
           / Space
           / \( Expr \)
    d Expr = ( Atom )+
    d File = ( Expr )*
)
```

- A grammar of a single phase names it `Parse`; it becomes one flat context.
- A target on no chain (nothing runs after it, and it runs after nothing) is reported.

## The first phase

- `File` lists the tokens **in the order Kate tries them**. Put keywords before identifiers, comments before operators.
- Only what `File` names becomes a rule. Helpers such as `Digit` are inlined.
- Productions may not be recursive here; a Kate rule is a regular expression.
- Inside a production, `|` alternatives are emitted longest fixed option first; `/` alternatives as written.

## The last phase (`Parse`)

The backend derives contexts from `File`. A context is *a place a line may begin* and holds only the rules its place reaches. A production becomes:

| Production shape | Becomes |
| --- | --- |
| Opens with a fixed character and closes with one (`\( Expr \)`) | A pushed context and a folding region. |
| Opens with a fixed character and runs to the line break | A context popped at the end of the line. |
| Carries `style` and has a regular form | One coloured rule. |
| Anything else | Transparent: its parts belong to whoever reached it. |

- **`Parse` must name every token it wants coloured**, including those a parser would skip (whitespace, comments). A token `Parse` never reaches is never matched. The idiom is `d Skipped = Space / Comment`, reached wherever tokens may appear.
- With `over(tokens)`, a terminal such as `\(` means the token with class `\(`. A terminal naming a class that nothing pushes is reported, which catches misspellings.
- Kate cannot reject input. Malformed text is still coloured.

## Attributes

| Attribute | Meaning |
| --- | --- |
| `style(Style Qualifier…)` | The colour. The first argument must be a Kate default style (case-insensitive); further arguments join into the itemData name, as in `Keyword.Control`. A production without `style` takes its context's colour. |
| `class(A B…)` | What the match is, for a later phase reading `over(…)`. Free text, several allowed. No colour. |
| `autoclass` | `class` with the macro's own name. |
| `push(list)` | Appends the match to `list`, which a later phase reads with `over(list)`. |
| `token`, `skip`, `string` | Ignored. Kate colours every character, so nothing is skipped. |

Default styles: `Normal`, `Keyword`, `Function`, `Variable`, `ControlFlow`, `Operator`, `BuiltIn`, `Extension`, `Preprocessor`, `Attribute`, `Char`, `SpecialChar`, `String`, `VerbatimString`, `SpecialString`, `Import`, `DataType`, `DecVal`, `BaseN`, `Float`, `Constant`, `Comment`, `Documentation`, `Annotation`, `CommentVar`, `RegionMarker`, `Information`, `Warning`, `Alert`, `Error`, `Others`. Any other first argument is an error.

### Language metadata (file-level `>` lines)

| Attribute | Default |
| --- | --- |
| `name` | The file name in Pascal case. Also names the output file. |
| `section` | `Sources` |
| `extensions` | `*.<name in lower case>`; several arguments become a list. |
| `version` | `1` |
| `kateversion` | `5.79` |
| `casesensitive` | `1`; write `casesensitive(0)` for case-insensitive keywords. |
| `mimetype`, `author`, `license`, `priority`, `weakDeliminator`, `additionalDeliminator` | Left out. |

## Limitations

- No recursive tokens; nesting belongs to `Parse` as a bracketing production.
- `|` is ordered longest fixed option first: exact for fixed-length options, approximate otherwise.
- A multi-line definition ends at the first line starting with none of its continuation markers; Kate cannot check that the line should have followed.

The full reference is `Docs/kate-generator.md` in the Py-PERG repository.
