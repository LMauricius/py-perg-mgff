"""Reading a grammar's own attributes as a backend's settings.

The `>` lines at the top of a file describe the grammar rather than any macro of
it: what the generated language is called, what it is filed under, which
extensions it claims. A backend reads them as settings, and every backend reads
them the same way, so the two spellings live here.

An attribute is a name and a list of arguments. `setting_value` is for the ones that
name one thing — `name(Toy)`, `section(Sources)` — and joins several arguments
with a space, so `extensions(*.toy *.t)` arrives as the list it looks like.
`setting_values` is for the ones that are a list proper, where each argument stands on
its own.

`language_name` is the one setting every backend naming a language reads, with
the same fallback, so it is spelled here once.
"""

from __future__ import annotations

from pathlib import Path

from ....mgff.systems.attributes import Attributes
from ..text.naming import pascal_case, safe_identifier


def setting_value(
    attributes: Attributes, key: str, default: str | None = None
) -> str | None:
    """One attribute as a single value, or a default when it was not written."""
    values = attributes[key].texts if key in attributes else []
    return " ".join(values) if values else default


def setting_values(attributes: Attributes, key: str) -> list[str]:
    """Every argument of one attribute, or an empty list when it was not written."""
    return attributes[key].texts if key in attributes else []


def language_name(attributes: Attributes, grammar_name: str) -> str:
    """What the generated language is called: `> name(…)`, else the grammar file.

    The file's words come first, so `my-toy.mgff` gives `MyToy` rather than a
    spelled-out hyphen, and a stem with nothing usable in it gives `Grammar`.
    A written name is returned as written: it is what the language is called,
    and a backend makes it safe for whatever it reaches (a path, an identifier).
    """
    return setting_value(attributes, "name") or safe_identifier(
        pascal_case(Path(grammar_name).stem), fallback="Grammar"
    )
