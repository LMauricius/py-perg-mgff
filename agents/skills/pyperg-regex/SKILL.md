---
name: pyperg-regex
description: Structure an MGFF grammar for `pyperg generate -g regex`, which writes one PCRE-style regular expression starting from the `Match` macro. Covers the no-targets rule, named capture groups via `store`, which recursion can be solved into repetition, and the errors for non-regular grammars. Use only when generating, or preparing a grammar to generate, with the regex backend.
---

# The regex backend

```sh
pyperg generate grammar.mgff -g regex -o out/    # writes out/<name>.regex, one line
```

The pattern uses the PCRE dialect read by Python's `regex` module, PHP, Perl, Java and Qt. Uncaptured groups are `(?:…)`, Unicode categories are `\p{…}`. The pattern is not anchored: use `re.fullmatch`, or wrap it in `\A(?:…)\z`.

## Required structure

- **No targets.** Every macro sits at file level. A `t` scope is reported. Prefix scopes are fine.
- **The expression starts at `Match`.** Only what `Match` reaches is generated.

```mgff
d Space = ( \_|\t )*
d Word  = ( a-z|A-Z|_ )+
d Digits = 0-9 Digits
         / 0-9

d Key = Word
      > store(key)
d Val = (Digits)/(Word)
      > store(value)

d Match = Space Key Space = Space Val Space
```

gives `[ \t]*(?P<key>[a-zA-Z_]+)[ \t]*=[ \t]*(?P<value>…)[ \t]*`.

## Capture groups

- `store(name)` on a production makes every call of it `(?P<name>…)`. The name is a letter or `_` followed by letters, digits or `_`.
- A production carrying `store` may be reached **only once**, since a group name may not repeat in one pattern. To capture the same rule under two names, wrap it in two productions (as `Key` and `Val` above).
- `push(…)` is reported: one match produces one result.

## Recursion

Recursion is solved into repetition when it is **linear**: every recursive call sits at the very start or the very end of its alternative (Arden's rule). Mutual recursion is solved the same way.

```
X = A X / B   becomes   A* B     (right-linear)
X = X A / B   becomes   B A*     (left-linear)
```

Reported as not regular, naming every culprit:

| Reason | Example |
| --- | --- |
| A recursive call has text on both sides (nesting). | `d Match = \( Match \) / a` |
| A recursive call is inside a repetition, choice or group. | `d X = ( a X )? b` |
| An alternative calls the recursive group twice. | `d Match = Match + Match` |
| Left-recursive in one alternative, right-recursive in another. | `d X = X a / b X / c` |
| Every alternative recurses, so nothing ever matches. | `d X = a X` |

Prefer writing repetition directly (`( 0-9 )+`); recursion is accepted, not encouraged.

## Choice

`/` maps exactly to alternation. `|` is emitted longest fixed option first: exact for fixed-length options, approximate otherwise, and lost entirely inside a recursion solved by Arden's rule.
