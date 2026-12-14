"""What the machine is made of: contexts, their rules, and how a rule matches.

Plain data, and all a backend spelling the machine has to read. Nothing here
derives anything; `build` fills these in.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .....mgff.common.rules import Rule
from ..highlight import START_PRODUCTION

#: What `Context.line_end` may say besides the name of a context.
STAY = "#stay"
POP = "#pop"


@dataclass(frozen=True, slots=True)
class Match:
    """How a rule recognises text.

    The rule tree is handed over unspelled: Kate picks the cheapest of its dozen
    rule kinds and TextMate has only an expression, and neither decision belongs
    here. `look_ahead` matches without consuming, which is how a chained line
    context leaves without eating text the context below it must still read.
    """

    rule: Rule
    look_ahead: bool = False
    #: Whether the match may only fire between word boundaries. A marker
    #: spelled as a letter — `d`, `t`, `p` — must not open a line inside a
    #: word, and nothing else in the machine cares where a word begins.
    word_boundary: bool = False


@dataclass(slots=True)
class ContextRule:
    """One rule of a context: what it matches, how it is coloured, where it goes.

    `pop` counts the contexts to leave, so a chain of line contexts returns to
    the scope it was entered from in one step.
    """

    match: Match
    styles: list[str] = field(default_factory=list)
    push: str | None = None
    pop: int = 0
    region: str | None = None


@dataclass(slots=True)
class Context:
    """One state of the machine: a place a line may begin, and its rules.

    `styles` colour whatever the context holds that no rule of its own claims,
    which is how a comment colours its body rather than only its `#`.
    """

    name: str
    styles: list[str] = field(default_factory=list)
    rules: list[ContextRule] = field(default_factory=list)
    line_end: str = STAY
    #: The production this context came from, for folding regions and messages.
    origin: str = ""


@dataclass(slots=True)
class Machine:
    """Every context, and the one a document starts in."""

    contexts: dict[str, Context] = field(default_factory=dict)
    start: str = START_PRODUCTION
