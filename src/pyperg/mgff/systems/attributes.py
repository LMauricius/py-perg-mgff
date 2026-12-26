"""Attributes (Part 3): the `>` lines a macro carries.

An attribute is an ordinary item, a call with or without arguments, so `token`,
`skip(false)` and `class(Keyword Control)` all read the same way: the item's
text outside the groups is the name, and the item itself is kept as written.

A macro written `d Head > Attributes` has no alternatives and exists only for
the attributes it carries. Naming such a macro among another macro's attributes
splices its list in, which is how a named list of attributes is reused.

A **scope** carries attributes too — the `>` lines at its top — and they are read
the same way, from the scope itself outwards, so a file and a target may reuse
the very same named lists a macro does.

What an individual attribute *means* is not decided here — that is the backend's
business. This module only reads them.
"""

from __future__ import annotations

from ...diagnostics.errors import SemanticError
from ..semantics.scope import MacroSource, Scope
from ..itemizing.cst import Item, render_item

class AttributeItems(list[Item]):
    """Every occurrence of one attribute, each the whole item as written.

    `class(a b)` is kept as that one item, groups, lines and span intact, so a
    backend may read it as an ordinary call (`item.groups`, `Group.items()`).
    Most attributes are only a list of words, and `arguments` and `texts` give
    that reading across every occurrence.
    """

    __slots__ = ()

    @property
    def arguments(self) -> list[Item]:
        """The items inside the groups of every occurrence, in order.

        `class(a b) class(c)` gives `a`, `b`, `c`; group and line boundaries
        are dropped.
        """
        return [argument for item in self for group in item.groups for argument in group.items()]

    @property
    def texts(self) -> list[str]:
        """`arguments` rendered back to text, e.g. `class(a b)` gives `["a", "b"]`."""
        return [render_item(argument) for argument in self.arguments]


#: Attributes as read: each name once, with every item written for it, in order
#: and repeats kept. `token class(a b)` gives `{"token": [token], "class":
#: [class(a b)]}`. This is the one shape every attribute reader, in the front
#: end and in the backends, takes and returns.
Attributes = dict[str, AttributeItems]


def collect_attributes(source: MacroSource) -> Attributes:
    """Every attribute of a macro, with attribute-only macros spliced in.

    The `>` lines accumulate, and an attribute naming a macro that matches
    nothing contributes that macro's own attributes in its place. Repeating an
    attribute extends its argument list rather than replacing it, repeats kept.
    """
    collected: Attributes = {}
    _collect_into(source.attributes, source.scope, collected, seen={source})
    return collected


def collect_scope_attributes(scope: Scope) -> Attributes:
    """Every attribute a scope carries, read the way a macro's are.

    A named list is looked up from the scope itself, so a target may reuse one
    written outside it and the file scope may reuse one of its own.
    """
    collected: Attributes = {}
    collected_from: set[MacroSource] = set()
    _collect_into(scope.attributes, scope, collected, seen=collected_from)
    return collected


def _collect_into(
    attributes: list[Item],
    scope: Scope,
    collected: Attributes,
    seen: set[MacroSource],
) -> None:
    """Fold one list of attributes into the accumulator, following references.

    `scope` is where a named list is looked up from. `seen` holds the macros
    already on the splice path, so a list that names itself is reported rather
    than followed forever. The macros themselves and not their names: a name is
    unique only within one scope, and two lists of one name in two scopes are
    two lists, either of which may name the other.
    """
    for item in attributes:
        name = item.text
        # A bare name naming an attribute-only macro is a reference to a named
        # list, not an attribute of its own.
        referenced = scope.find_source(name) if item.is_bare_text else None
        if referenced is not None and referenced.matches_nothing:
            if referenced in seen:
                raise SemanticError(
                    f"attribute list {name!r} refers to itself", item.span
                )
            _collect_into(
                referenced.attributes,
                referenced.scope,
                collected,
                seen | {referenced},
            )
            continue
        collected.setdefault(name, AttributeItems()).append(item)
