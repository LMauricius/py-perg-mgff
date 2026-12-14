# The TextMate generator

```
pyperg generate mygrammar.mgff -g html -o out/
```

This backend writes **HTML documentation**: a list of `.html` files containing snippets,
describing defined productions.
Only the productions with `doc` attributes are written to the output directory.

This is very useful for generating a more readable version of the grammar specification, at a possible cost of formality.
Such documentation can be easier to navigate and search for concrete alternatives a user is interested in. The extra readability comes from structured and stylistic options not possible to use in plain text.

Example output for a language with productions `IfStatement` and `Expression` in the `Parser` target (or where only those two have `doc` attributes):

```
out/
└── Parser/
    ├── IfStatement.html
    └── Expression.html
```

These aren't full HTML documents.
While they can be perfectly opened with any browser or HTML viewer,
they are meant to be copied to proper HTML documents as `div`s.

---


## The phases it reads

It reads all phases individually, and each one gets a separate directory in the output.
When a phase is specified to be run over another,
the HTML generation can still use and expand productions defined in previous phases.


```mgff
t Lex (
    ...
)

t Parse (
    > post(Lex) over(tokens)
    ...
)
```

## `html` and `doc` attributes

A `html` attribute describes how the production will look when output as HTML.
The single argument of the `html` attribute is mostly written verbatim,
with separate lines, tags, text and spaces preserved, but with arguments and productions expanded.

Example:
```

```

Every production with a `doc` attribute gets its separate file.
Of course, this can be used to write extra files that don't correspond
to productions actually used by the language.
In such cases the `doc`-only production usually wouldn't have any defined alternatives,
just the attributes list with `doc` and `html` attributes

---

## Limitations

- **`Parse` output does not validate.** It highlights and folds what your
  grammar describes; a grammar that accepts only well-formed input still colours
  malformed input.
- **A context holds what it reaches.** A token `Parse` never names is never
  matched, which is why a grammar written for a highlighter names the tokens a
  parser would skip.
- **A line role ends where the next line says.** A definition ends at the first
  line beginning with none of its continuation markers; whether that line
  *should* have followed is not something a highlighter can see.
- **No recursive tokens.** A `Lex` production that reaches itself is rejected,
  because a `match` is an expression. Nesting has to be written as a bracketing
  `Parse` production.
- **One line at a time.** A `match` pattern is matched within a line, so a token
  cannot span one. A construct that does has to be written as a span — a
  production opening and closing with fixed characters — which is what
  `begin`/`end` is for.
- **Longest-match choice is ordered, not measured.** For `|` the options are
  emitted longest fixed option first, which is exact for fixed-length options
  and an approximation otherwise.
- **No case-insensitive matching.** MGFF has no spelling for it.
- **A token that can match nothing is left out**, with a note on standard error.
  A zero-width pattern makes no progress and so can never highlight anything.
- **Nothing is skipped.** As with Kate, `skip` has no meaning: an editor shows
  every character, and a token styled `Normal` is what "invisible" means here.

[oniguruma]: https://github.com/kkos/oniguruma/blob/master/doc/RE
