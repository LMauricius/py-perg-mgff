---
name: pyperg-antlr
description: Structure an MGFF grammar for `pyperg generate -g antlr`, which writes one combined ANTLR 4 `.g4` grammar (lexer and parser). Covers the two required phases, tokens versus fragments, `skip`, channels via a second `push`, `store`/`push` labels, left recursion handling, and ANTLR-specific limits. Use only when generating, or preparing a grammar to generate, with the antlr backend.
---

# The antlr backend

```sh
pyperg generate grammar.mgff -g antlr -o out/      # writes out/<Name>.g4
antlr4 -Dlanguage=Python3 -o generated out/Name.g4
```

The file and grammar are named by the file-level `> name(…)` attribute, or the file name in Pascal case. Parser rules come out in lower case, lexer rules in upper case.

## Required structure

Exactly **two phases**: a first one reading text (the lexer) and **`Parse`** (the parser). One or three phases are reported.

```mgff
> name(Demo)

t Lex (
    d Digit  = 0-9
    d Number = ( Digit )+
             > class(Number) push(tokens)
    d Plus   = +
             > class(+) push(tokens)
    d LParen = \(
             > class(\() push(tokens)
    d RParen = \)
             > class(\)) push(tokens)
    d Space  = ( \_|\t|\n )+
             > class(Space) push(tokens) skip
)

t Parse (
    > post(Lex) over(tokens)

    d Expr = Expr Plus Expr
           / Number
           / \( Expr \)
)
```

- With `over(tokens)`, `\(` in `Parse` means the token whose class is `\(`. Without `over`, a fixed string in `Parse` becomes an inline ANTLR literal (an implicit token), which wins over broader lexer rules covering the same text.
- Mixfix macros are expanded before the backend sees them; use them freely.

## Lexer rules

- A lexer production is a **token** if it carries `token`, or `class(…)` with `push(…)`. Anything else becomes a `fragment`.
- The parser cannot call a fragment; doing so is reported. Add `> token` (or a class and push).
- Tokens are written in grammar order. ANTLR picks the longest token and breaks ties by order, so put keywords before identifiers.
- `skip` becomes `-> skip`. `skip(false)` opts out of a shared attribute list that skips.
- **A second list in `push` is a channel.** `push(tokens) push(comments)` becomes `-> channel(HIDDEN)`. Only one such list is allowed per grammar.
- A character set of several characters belongs in the lexer. Written in `Parse`, it is reported; give it a lexer rule.

## Labels

`store(field)` on a production gives `field=rule` at every call; `push(list)` gives `list+=rule`. A field matched more than once (inside a repetition) becomes `+=` throughout. `push` to the token list itself names no field.

## Left recursion

- **Direct** left recursion (`Expr = Expr Op Expr / …`) is kept; ANTLR derives precedence from alternative order (earlier binds tighter).
- **Indirect** left recursion through several rules is rewritten into repetitions; alternative order inside the cycle is lost.
- Reported as errors: every alternative recursing (`d A = A + A`), an alternative that is only the recursive call (`d A = A`), and a recursive call reached through a group or after something that may match nothing (`d A = ( A + )? b`).

## Choice

`/` maps exactly to ANTLR alternation. `|` maps exactly in the lexer (ANTLR takes the longest lexer match anyway); in the parser the longest fixed option is written first, which is approximate for variable-length options.

## Limitations

- Only `?`, `*` and `+` repetition.
- One hidden channel.
- No start rule is marked and nothing is anchored. `File` is written first if present; append `EOF` to the start rule when the whole input must be consumed.
- Rule names may collide with reserved words of an ANTLR target language (a rule `file` is refused by the Python target). Rename the macro.
