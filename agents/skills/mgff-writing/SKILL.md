---
name: mgff-writing
description: Write, edit, review and debug grammars in MGFF (Macro Grammar Functional Form), the grammar notation of Py-PERG, in `.mgff` files. Covers the lexical structure (items, groups, escapes), line roles (`d`, `/`, `|`, `>`, `t`, `p`, `#`), macros with parameters, targets and prefixes, built-in repetition, choice and character sets, the `store`/`push`/`class` attributes, and the mistakes that read as valid but mean something else. Use whenever creating or changing an `.mgff` file or translating another grammar notation (EBNF, ANTLR, regex, PEG) into MGFF.
---

# Writing MGFF

MGFF describes tokens and grammar in one notation. A file is read in three layers, and most mistakes come from mixing them up:

1. **Shape.** Text splits into lines, items and groups. Nothing has meaning yet.
2. **Roles.** The first item of a line decides what the line is.
3. **Built-ins.** Repetition, choice and character sets are recognised by an item's shape.

After every edit, validate as described in *Checking your work*. Never hand back an `.mgff` file that has not been through `pyperg`.

## Layer 1: shape

- **Items** are separated by spaces or tabs. That is the only job whitespace has: it never matches input. `< =` is a sequence of the two characters `<` and `=`, and matches only `<=`.
- **Groups** are `( … )`, and parentheses are the only brackets. `[ ] { } < > " '` are ordinary text. There are no quotes; literals are written bare.
- A group and the text glued to it form **one item**, however many spaces or newlines it contains. `( . ( Digit )+ )?` is one item.
- Inside an item, text and groups alternate. `(a)(b)` is an error; two groups need text between them.
- A line ends at a newline outside every group. A group may span lines; its lines are joined into one sequence.

### Escapes

The set is closed: anything else after `\` is an error, so `\*` is invalid (write `*`). An escaped character is always plain text; `\x28` is a `(` character, never a group.

| Escape | Character |
| --- | --- |
| `\(` `\)` `\\` | The character itself. |
| `\_` | Space (MGFF's own escape). |
| `\t` `\n` `\r` `\a` `\b` `\f` `\v` `\0` | The usual control characters. |
| `\xhh` `\uhhhh` `\Uhhhhhhhh` | A code point, with exactly 2, 4 or 8 hex digits. |
| `\<NAME>` | A character by Unicode name, upper case, `_` for spaces: `\<GREEK_SMALL_LETTER_ALPHA>`. |

A backslash followed by a space is an error: write `\_`.

**Comments are lexed too.** A `#` line still has to be well-formed text. An unbalanced `(` or an unknown escape such as `\d` inside a comment is an error. Write `\(` or `\\` there.

## Layer 2: line roles

| First item | Role |
| --- | --- |
| *(none)* | Blank; ignored. |
| `#` | Comment. Must be a separate item: `#note` is an error, `# note` is a comment. |
| `d` | Definition: `d Head = Body`, or `d Head > Attributes`. |
| `/` | Next alternative, order-based (first success wins). |
| `\|` | Next alternative, length-based (longest match wins; ties go to the earliest). |
| `>` | Attributes of the macro above, or of the enclosing scope. |
| `t` | Target (generation phase): `t Name ( … )`, top level only. |
| `p` | Prefix scope: `p Prefix ( … )`. |

Any other first item is an error. In particular, **a body cannot continue on the next line without a marker**. Wrap the body in a group instead:

```mgff
d Statement = (
    i f Condition
    t h e n Block
)
```

### Definitions and alternatives

```mgff
d Expr = Term + Expr
       / Term - Expr
       / Term
       > store(expr)
```

- The first `=` right after the head separates head from body; later `=` items are ordinary text.
- All alternatives of one macro use the same marker. Mixing `/` and `|` is an error.
- `#` lines between alternatives are allowed.
- `>` lines end the alternatives. Several `>` lines accumulate. An alternative after a `>` line is an error.
- Only the **first** item is a marker. In `/ Factor / Term` the second `/` is a literal character.
- `d Name > attrs` defines a **named attribute list**. Naming it among another macro's attributes splices it in:

```mgff
d Token > class(Word) push(tokens)
d Ident = Letter ( AlNum )*
        > Token
```

### Parameters (mixfix macros)

```mgff
d sep(R)by(S) = R ( S R )*
d Args = sep(Expr)by(,)
```

The head's text (`sep`, `by`) is the name; each group declares one parameter. A call repeats the skeleton with arguments, glued into one item. Expansion is capture-free substitution; a multi-item argument stays grouped. Recursion through macros is allowed.

### Targets, prefixes and scope attributes

```mgff
> name(Toy) extensions(*.toy)

t Lex (
    d Number = ( 0-9 )+
             > class(Number) push(tokens)
)

t Parse (
    > post(Lex) over(tokens)
    d File = ( Number )*
)
```

- A `>` line **before the first definition** of a scope carries that scope's attributes (file, target or prefix). After it, it is an error.
- `post(Other)` chains phases. The phase without `post` runs first and reads text.
- `over(list)` makes the phase read the list an earlier phase filled with `push(list)`. A terminal such as `\(` then means *the match whose class is `\(`*. Without `over`, the later phase reads the text again.
- `p Util_ ( … )` prepends `Util_` to every name defined directly inside. Inside, call by local name; outside, by full name. Prefixes nest.
- Macros at file level (outside every `t` and `p`) are visible to all targets. Put shared utilities there.

Which target names a backend needs, and which attributes it reads, depends on the backend. That belongs to the `pyperg-usage` skill.

## Layer 3: built-ins and lookup

| Shape | Meaning |
| --- | --- |
| `( R )+` `( R )*` `( R )?` | One or more, zero or more, optional. |
| `(A)\|(B)\|(C)` | Inline length-based choice. |
| `(A)/(B)/(C)` | Inline order-based choice. |
| Character set | One character from a union of parts separated by `\|`, with no spaces. |

A character set part is one of:

- a single character: `a`, `\_`, `é`;
- a range: `0-9`, `a-z`;
- a Unicode category: two-letter (`Lu`, `Nd`) or long form (`Uppercase_Letter`, `Decimal_Number`, `Letter`, `Number`).

Examples: `a-z|A-Z|_`, `Letter|Decimal_Number|_`, `\_|\t|\n`. Since no part is empty, `a||` is the set of `a` and `|`, and `|` alone is the set of `|`.

### How an item is read

Each body item is matched against this list, top to bottom, and the first fit wins:

1. subgroup `( … )`, repetition, inline choice;
2. constructs added by the chosen backend;
3. a call with arguments, such as `sep(x)by(y)`;
4. a character set of **two or more** parts;
5. a call by bare name, such as `Digit`;
6. a single character, range or category.

Consequence: a macro you define named `e`, `L`, `0-9` or `Letter` **hides** that character, range or category everywhere it is visible. Avoid single-character macro names entirely.

### Multi-character literals

There are none. A keyword is a sequence of single characters:

```mgff
d If = i f
d Le = < =
```

## Mistakes that look valid

Each of these passes or nearly passes, and means something other than intended.

| Written | Actually | Write instead |
| --- | --- | --- |
| `d K = if` | Unknown name `if` (two characters is neither a set nor a category). | `i f` |
| `d X = a \| b` | The three-character sequence `a`, `\|`, `b`. | `a\|b` (set) or `(a)\|(b)` (choice) |
| `( a ) +` | The group, then a literal `+`. | `( a )+` |
| `(a)\|(b)/(c)` | Unknown name; separators may not mix. | `( (a)\|(b) )/(c)` |
| `Foo\|a` | Unknown name; `Foo` is not a set part. | `(Foo)\|(a)` |
| `d e = …` then `e l s e` | `e` calls the macro, not the letter. | Never name a macro with one character. |
| `L` | The letter `L`, not "any letter". | `Letter` |
| `\d`, `\w`, `\s`, `\*`, `\.` | Escape errors. | `0-9`, `Letter\|Decimal_Number\|_`, `\_\|\t`, `*`, `.` |
| `"abc"` | The characters `"abc"` glued as one name. | `a b c` |
| Body continued on a new line | Error: the line has no role. | Wrap in `( … )`, or start a `/` alternative. |
| `\|` for priority | Longest match, not first match. | `/` when order matters. |

## Writing well

- Name the tokens by what they are (`Number`, `Ident`), helpers by their content (`Digit`, `AlNum`). Pascal case is the convention.
- Prefer `/` unless you really mean longest match; keywords versus identifiers is a classic case for `|` or for listing the keyword first under `/`.
- Use mixfix macros for repeated shapes (`sep(R)by(S)`, `between(L)and(R)`) and keep them at file level.
- Put `store(field)` and `push(list)` on the production whose match goes there, not at the call site. A production used in two roles needs two productions.
- Align `=`, `/`, `|` and `>` for readability; layout carries no meaning.

## Checking your work

Run both, every time. `check` covers shape and roles only; it does **not** resolve names, so an undefined name passes it.

```sh
pyperg check grammar.mgff                     # shape and line roles
pyperg generate grammar.mgff -g dump -o /tmp  # resolves every name and built-in
```

When a specific backend is the goal, generate with that backend instead of `dump`, since backends add constructs and constraints of their own. Errors quote the line with a caret under the culprit and exit with status 1.

If `pyperg` is not on `PATH`, run `python -m pyperg` from an environment where the package is installed (see the `pyperg-usage` skill).

## Complete example

```mgff
# A tiny calculator.

t Lex (
    d Digit  = 0-9
    d Number = ( Digit )+ ( . ( Digit )+ )?
             > class(Number) push(tokens)
    d Op     = < =
             | <
             | +
             | -
             > class(Op) push(tokens)
    d LParen = \(
             > class(\() push(tokens)
    d RParen = \)
             > class(\)) push(tokens)
    d Comma  = ,
             > class(,) push(tokens)
    d Space  = ( \_|\t|\n )+
             > class(Space) push(tokens) skip
)

d sep(R)by(S) = R ( S R )*

t Parse (
    > post(Lex) over(tokens)

    d Expr   = Term Op Expr
             / Term
    d Term   = Number
             / \( Expr \)
    d File   = sep(Expr)by(,)
)
```
