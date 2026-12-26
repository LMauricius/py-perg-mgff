"""Where a match goes: the fields and lists a production writes itself into.

A grammar that only recognises text has nothing to say here. One that produces
something — a parse tree, a token list, a stream of anything — needs to say
*where* each match ends up, and MGFF says it with two attributes on the match
itself rather than at the place it is used:

    d Condition = Expression
                > store(condition)

    d Keyword = i f / e l s e
              > class(Keyword) push(tokens)

`store(field)` assigns the match to one field of whatever called it; `push(list)`
appends it to a named list. The two are the same idea for a field that holds one
thing and a field that holds many. Storing the same field twice from one caller
is not allowed; pushing is the way to say "again".

Keeping the name on the rule rather than on the call site means a production is
written once and read the same way everywhere, and everything about a match — its
class, its style, where it goes — is in one attribute list. It also means a
production used in two places writes to the same field in both, which is usually
what was meant and is otherwise a sign the two uses want two productions.
"""

from __future__ import annotations

import re

from ....diagnostics.errors import GeneratorError
from ....mgff.systems.attributes import Attributes

#: What a field or a list may be called. Deliberately an identifier, since a
#: field name has to survive into whatever the backend generates.
VALID_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _checked_name(name: str, owner: str, kind: str) -> str:
    """A field or list name, rejected unless it is an identifier.

    `owner` is whatever carries the attribute, for the message.
    """
    if not VALID_NAME.fullmatch(name):
        raise GeneratorError(
            f"{name!r} on {owner!r} is no name for a {kind}; a name is a "
            "letter or an underscore followed by letters, digits or underscores"
        )
    return name


def stored_field_of(attributes: Attributes, name: str) -> str | None:
    """The field a match is assigned to (`store(field)`), or None when it is not.

    `name` is whatever carries the attributes (a production, a macro), and is
    only used to point at it in a message.
    """
    if "store" not in attributes:
        return None
    arguments = attributes["store"].texts
    if len(arguments) != 1:
        raise GeneratorError(
            f"`store` on {name!r} takes one name, as in "
            f"`> store(condition)`; this one has {len(arguments)}"
        )
    return _checked_name(arguments[0], name, "field")


def pushed_list_names_of(attributes: Attributes, name: str) -> list[str]:
    """The lists a match is appended to (`push(list …)`); empty when it is not.

    Several may be named, so one match can reach a token list and a channel of
    its own without being written twice. `name` is as for `stored_field_of`.
    """
    if "push" not in attributes:
        return []
    arguments = attributes["push"].texts
    if not arguments:
        raise GeneratorError(
            f"`push` on {name!r} needs a list, as in `> push(tokens)`"
        )
    return [_checked_name(one, name, "list") for one in arguments]
