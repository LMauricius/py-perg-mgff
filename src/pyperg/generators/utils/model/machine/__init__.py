"""The pushdown machine a highlighting backend spells.

Kate's contexts and TextMate's `begin`/`end` patterns are the same machine over
text: a stack of states, each an ordered list of rules, where a rule may colour
what it matched, push a state, pop back, or stay. The machine is therefore
derived once here, format-independently; `kate` and `textmate` only spell it.

    Machine                       Kate                    TextMate
    ------------------------------------------------------------------------
    Context                       <context>               a repository entry
    Context.styles               attribute=              contentName
    Context.line_end              lineEndContext=         while
    ContextRule.push              context="X"             begin + patterns
    ContextRule.pop               context="#pop"          the end expression
    ContextRule.region            beginRegion/endRegion   the bracket pair

What the backends could not ask before is **what may appear where**. A context
holds the rules its position in the grammar reaches and nothing else, so a
marker is a keyword only where a line may begin with one, a subgroup holds no
definitions because nothing spelling one is reachable from it, and a comment
stays a comment across the lines its group spans.

**A state is a place a line may begin.** `split_at_line_breaks` reads a rule tree as "what may
appear on this line" and "what is left for the next one", the states are the
distinct leftovers, and a line break moves between them. That is what carries a
definition on to its alternative lines without a lookahead the grammar cannot
spell: the leftover after the first line is a state of its own, and a line
matching nothing in it pops the whole chain so the scope below reads the line
from its first character.

A newline is never matched by a rule — a line is all a highlighter sees at once
— so a `\\n` written in a `Parse` rule shapes the machine instead of being
matched by it.

The package is four parts, each importable on its own:

    types     the machine itself: `Machine`, `Context`, `ContextRule`, `Match`
    lines     `LineSplitter`: a rule tree read as lines
    classify  `Classifier`: each production as a span, a token or transparent
    build     `MachineBuilder`: the three above put together
"""

from .build import MAX_LINE_STATES, MachineBuilder
from .classify import INLINE, SPAN, TOKEN, Classifier, FixedCharacter
from .lines import LineSplit, LineSplitter
from .types import POP, STAY, Context, ContextRule, Machine, Match

__all__ = [
    "INLINE",
    "MAX_LINE_STATES",
    "POP",
    "SPAN",
    "STAY",
    "TOKEN",
    "Classifier",
    "Context",
    "ContextRule",
    "FixedCharacter",
    "LineSplit",
    "LineSplitter",
    "Machine",
    "MachineBuilder",
    "Match",
]
