"""What each production is to the machine: a span, a token, or transparent.

    span     opens a context of its own: a bracketed pair, or a role running to
             the end of its line
    token    one rule, coloured by its own styles
    inline   transparent: its parts belong to whoever reached it

The classifier reads a table of productions and nothing else of a model, so it
serves one target, several merged, or a table a backend put together itself.
"""

from __future__ import annotations

from collections.abc import Mapping

from .....mgff.common.rules import Reference, Rule
from .....mgff.systems.grammar import Production, rule_finder
from ...attributes.styles import styles_of
from ...rules.regex import regex_of
from ...rules.walk import single_character
from .lines import can_reach_newline, merged_top_level_parts

#: What a production becomes in the machine.
SPAN = "span"  # a context of its own
TOKEN = "token"  # one rule, coloured by its styles
INLINE = "inline"  # transparent: its parts belong to whoever reached it

#: A fixed character that opens or closes a span, and the styles it carries.
#: A marker written as a macro of its own — `d DefMarker = d > style(Keyword)` —
#: keeps its style here while the context it opens keeps another, which is how a
#: keyword opens a span whose body is not a keyword.
FixedCharacter = tuple[str, list[str]]


class Classifier:
    """Says what each production of a table is, and remembers the answer.

    The answers depend on each other — asking what a production is asks what the
    productions it reaches are, itself among them — so they are settled together
    rather than one at a time. Answering the first question classifies every
    production, starting from "all transparent" and recomputing until nothing
    changes. A classification read off a fixpoint is the same whichever
    production was asked about first; one computed while another was still being
    answered would not be.
    """

    def __init__(self, productions: Mapping[str, Production]) -> None:
        #: The table being classified: one target's productions, normally.
        self.productions = productions
        #: The same table read as rules alone, which is all `regex_of` and
        #: `can_match_empty` follow a reference into.
        self.find_rule = rule_finder(productions)
        self.roles: dict[str, str] = {}
        #: True while the fixpoint is being computed, so the recomputation reads
        #: the round's answers instead of starting a round of its own.
        self.resolving_roles = False

    def production_named(self, name: str) -> Production | None:
        """One production of the table by name."""
        return self.productions.get(name)

    def transparent_rule(self, name: str) -> Rule | None:
        """The rule of a transparent production, None for any other name.

        This is the lookup `lines` asks for: what it answers for is walked into,
        and everything else is a part of its own.
        """
        production = self.productions.get(name)
        if production is None or self.role_of(production) != INLINE:
            return None
        return production.rule

    def role_of(self, production: Production) -> str:
        """Whether a production is a span, a token or transparent."""
        if production.name not in self.roles and not self.resolving_roles:
            self._resolve_pending_roles()
        return self.roles.get(production.name, INLINE)

    def _resolve_pending_roles(self) -> None:
        """Classify every production, iterating until the answers stop moving.

        The rounds are bounded by the number of productions, which no chain of
        answers depending on answers can outrun, and the last round is the one
        that finds nothing left to change.
        """
        self.resolving_roles = True
        try:
            self.roles = {name: INLINE for name in self.productions}
            for _ in range(len(self.productions) + 1):
                found = {
                    name: self._role_for(production)
                    for name, production in self.productions.items()
                }
                if found == self.roles:
                    break
                self.roles = found
        finally:
            self.resolving_roles = False

    def _role_for(self, production: Production) -> str:
        if self.brackets_of(production) or self.line_openings_of(production):
            return SPAN
        # A production nothing would colour is no rule of its own: whatever
        # reached it colours it, which is what keeps whitespace and punctuation
        # out of the contexts as rules.
        if styles_of(production.attributes, production.name) not in ([], ["Normal"]) and self.is_regular(
            production
        ):
            return TOKEN
        return INLINE

    def is_regular(self, production: Production) -> bool:
        """Whether one expression can match the production.

        A production that reaches itself cannot be a token: a rule matches with
        an expression, and an expression does not recurse. It is transparent
        instead, and whatever it holds is read where it was reached.
        """
        return regex_of(production.rule, self.find_rule) is not None

    # -- what a production opens and closes with ---------------------------

    def fixed_character_of(self, part: Rule) -> FixedCharacter | None:
        """The one character a part matches, with the styles it carries.

        A part naming a macro is followed, so a marker keeps the class its own
        definition gave it — which is what tells `d` apart from the body it
        opens.
        """
        char = single_character(part)
        if char is not None:
            return (char, [])
        if isinstance(part, Reference):
            production = self.production_named(part.name)
            if production is not None and len(production.alternatives) == 1:
                char = single_character(production.alternatives[0])
                if char is not None:
                    return (char, styles_of(production.attributes, production.name))
        return None

    def spanning_alternatives(self, production: Production) -> list[list[Rule]]:
        """The alternatives long enough to open and close something.

        An alternative of one part brackets nothing — `d Atom = Number / \\( Expr \\)`
        has one of each — so it is left to the context that reached the
        production.
        """
        return [
            parts
            for alternative in production.alternatives
            if len(parts := merged_top_level_parts(alternative)) >= 2
        ]

    def brackets_of(
        self, production: Production
    ) -> tuple[FixedCharacter, FixedCharacter] | None:
        """The fixed pair a production wraps things in, or None.

        Every spanning alternative must agree on the pair, and neither end may
        be a newline: a pair is what an editor folds, and a line break is not
        text.
        """
        found: tuple[FixedCharacter, FixedCharacter] | None = None
        for parts in self.spanning_alternatives(production):
            opening, closing = (
                self.fixed_character_of(parts[0]),
                self.fixed_character_of(parts[-1]),
            )
            if opening is None or closing is None:
                return None
            if "\n" in (opening[0], closing[0]):
                return None
            if found is not None and (found[0][0], found[1][0]) != (
                opening[0],
                closing[0],
            ):
                return None
            found = (opening, closing)
        return found

    def line_openings_of(self, production: Production) -> list[FixedCharacter]:
        """The characters a production opens with when it runs to a line break.

        This is a line role: `d …` is a definition to the end of its line, `# …`
        a comment to the end of its own. It closes where the line does rather
        than on a character, so it folds nothing and pops itself. Unlike a
        bracket pair the alternatives may disagree — an alternative line opens
        with `|` or with `/` — and each opening becomes a rule of its own
        entering the same context.

        A role reaching past its first line, as a definition reaches its
        alternative lines, is still one span: where it ends is what the chain of
        line contexts works out.
        """
        found: list[FixedCharacter] = []
        alternatives = self.spanning_alternatives(production)
        if not alternatives or len(alternatives) != len(production.alternatives):
            return []
        if not self.crosses_line(production.rule):
            return []
        for parts in alternatives:
            opening = self.fixed_character_of(parts[0])
            if opening is None or opening[0] == "\n":
                return []
            if opening[0] not in [char for char, _ in found]:
                found.append(opening)
        return found

    # -- line breaks -------------------------------------------------------

    def crosses_line(self, node: Rule) -> bool:
        """Whether a node can reach a newline, transparent productions included."""
        return can_reach_newline(node, self.transparent_rule)
