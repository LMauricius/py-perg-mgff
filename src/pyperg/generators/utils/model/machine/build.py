"""Deriving the machine: one context per place a line may begin.

`MachineBuilder` asks the `Classifier` what each production is and the
`LineSplitter` what each rule puts on a line, and files the answers as the
contexts and rules of `types`. It is the only part that knows all the others.
"""

from __future__ import annotations

from collections.abc import Mapping

from .....diagnostics.errors import GeneratorError
from .....diagnostics.span import Position, Span
from .....mgff.common.characters import CHARACTER, CHARACTER_SET
from .....mgff.common.rules import Choice, MacroCall, Reference, Repetition, Rule
from .....mgff.itemizing.cst import Item, Text
from .....mgff.systems.grammar import Production
from ...attributes.styles import styles_of
from ...rules.regex import regex_of
from ...rules.walk import FindRule, can_match_empty
from ...text.naming import NameAllocator, safe_identifier
from ...text.words import is_word_character
from ..highlight import START_PRODUCTION
from .classify import INLINE, SPAN, TOKEN, Classifier
from .lines import (
    EMPTY,
    LineSplitter,
    add_unseen,
    merged_top_level_parts,
    sequence_rule,
    state_key_of,
)
from .types import POP, STAY, Context, ContextRule, Machine, Match

#: How long a chain of line contexts may grow before the rule that spells it is
#: called endless. A role carrying on to a further line leaves a state behind,
#: and a rule leaving *more* behind on every line (`d B = \\n B a`) has no
#: machine at all, since the states never repeat.
MAX_LINE_STATES = 64


class MachineBuilder:
    """Derives the machine from a table of productions: one context per place a
    line begins.

    The walk is demand-driven — a state is requested, built, and whatever it
    reaches is requested in turn — so a recursive grammar terminates for the
    same reason the resolver does.
    """

    def __init__(
        self, productions: Mapping[str, Production], order: list[str] | None = None
    ) -> None:
        #: The order tokens are tried in where a context holds several: the
        #: names first to last, and every token not named after them. A backend
        #: with a `Lex` phase passes the order its `File` lists them in.
        self.order = order or []
        self.classifier = Classifier(productions)
        self.line_splitter = LineSplitter(self.classifier.transparent_rule)
        self.machine = Machine()
        self.names = NameAllocator()
        #: The context each state key was given.
        self.states: dict[str, str] = {}
        #: The context each span production's body is read in.
        self.spans: dict[str, str] = {}

    # -- the whole machine -------------------------------------------------

    def build(self, start: str = START_PRODUCTION) -> Machine:
        """Build every context reachable from the production named `start`.

        A table without that production gives a machine with no contexts, which
        is for the caller to report: whether a missing start is an error
        depends on what the backend requires of a grammar.
        """
        production = self.classifier.production_named(start)
        if production is None:
            return self.machine
        self.machine.start = self.context_for(
            [production.rule], name=start, styles=[], depth=0
        )
        return self.machine

    # -- contexts ----------------------------------------------------------

    def context_for(
        self,
        tails: list[Rule],
        name: str,
        styles: list[str],
        depth: int,
        escapable: bool = False,
        pushed: bool = False,
    ) -> str:
        """The context a set of rule tails begins a line in, built once per state.

        A state is *what may be matched here and what follows it*, not the rule
        trees it was reached through: `File` and the repetition it unfolds into
        leave the same thing behind and are one context. `depth` counts the
        contexts pushed to reach this one within the same production, which is
        what a chained line context pops back over, and `escapable` says whether
        leaving that way is allowed at all — a bracketed span ends on its
        closing character and nowhere else.

        `pushed` marks the body of a span. Such a state is entered by a push and
        left by a pop, which the state a document starts in is neither, so the
        two never share a context however alike what they match — a grammar whose
        brackets hold exactly what the file holds would otherwise pop at the top.
        """
        if depth > MAX_LINE_STATES:
            raise GeneratorError(
                f"the rule {_production_name_of_chain(name)!r} leaves more behind after every line "
                "break, so it never reaches a line it could end on. A highlighter "
                "reads one line at a time, and a role that carries on has to carry "
                "on into the same thing each time"
            )

        parts, leftovers = self.parts_and_leftovers_of(tails)
        # The styles and the way in belong to the key: an attribute line and an
        # alternative line may leave the same thing behind and still not be the
        # same state.
        key = f"{self.state_signature(tails)}#{depth}#{','.join(styles)}#{pushed:d}"
        found = self.states.get(key)
        if found is not None:
            return found

        context = Context(
            name=self.names.allocate(safe_identifier(name) or "Context"),
            styles=list(styles),
            origin=name,
        )
        self.states[key] = context.name
        self.machine.contexts[context.name] = context
        # Extended rather than assigned: the walk below reaches the states this
        # one leads to, and a span whose body is this very state inserts its
        # closing rule while we are still here. Assigning would drop it.
        context.rules.extend(self.rules_for_production(parts, styles))

        if escapable and depth > 0:
            # A chain must be able to leave: a line beginning with something
            # none of its rules knows pops the whole chain, so the context below
            # reads that line from its first character.
            context.rules.append(
                ContextRule(
                    match=Match(rule=_any_character(), look_ahead=True), pop=depth + 1
                )
            )

        # Where the next line begins: the leftovers, as a state of their own. A
        # state whose next line is itself simply stays, which is what a run of
        # lines all alike — a scope, the lines of a group — amounts to. A
        # leftover of nothing is a line role that has said all it had to say.
        following = [
            left for left in leftovers if state_key_of(left) != state_key_of(EMPTY)
        ]
        if not following:
            if leftovers and escapable:
                context.line_end = POP
        elif self.state_signature(following) == self.state_signature(tails):
            context.line_end = STAY
        else:
            context.line_end = self.context_for(
                following, f"{name}Line", styles, depth + 1, escapable, pushed
            )
        return context.name

    # -- states ------------------------------------------------------------

    def parts_and_leftovers_of(
        self, tails: list[Rule]
    ) -> tuple[list[Rule], list[Rule]]:
        """What a state matches on its line, and what it leaves for the next."""
        parts: list[Rule] = []
        leftovers: list[Rule] = []
        for tail in tails:
            line = self.line_splitter.split_at_line_breaks(tail)
            add_unseen(parts, line.matched_on_this_line)
            add_unseen(leftovers, line.left_for_next_line)
        return parts, leftovers

    def state_signature(self, tails: list[Rule]) -> str:
        """What tells one state from another, whatever it was reached through."""
        parts, leftovers = self.parts_and_leftovers_of(tails)
        return f"{_state_key_of_tails(parts)}=>{_state_key_of_tails(leftovers)}"

    # -- rules -------------------------------------------------------------

    def rules_for_production(
        self, parts: list[Rule], styles: list[str]
    ) -> list[ContextRule]:
        """The rules a line's worth of parts contributes, pushes before matches.

        A push comes first so an opening character is not eaten by a token of
        the same shape; among the matches the `Lex` order wins where the grammar
        gave one, and the order written wins otherwise.
        """
        pushes: list[ContextRule] = []
        matches: list[tuple[int, ContextRule]] = []
        seen: set[str] = set()

        for part in self.with_transparent_calls_expanded(parts):
            key = state_key_of(part)
            if key in seen:
                continue
            seen.add(key)
            part = self.made_to_consume_input(part)
            if part is None:
                continue
            production = self._production_called_by(part)
            if production is None:
                matches.append(
                    (len(self.order), ContextRule(match=Match(part), styles=list(styles)))
                )
                continue
            kind = self.classifier.role_of(production)
            if kind == SPAN:
                pushes.extend(self.span_rules(production, styles))
            elif kind == TOKEN:
                rank = (
                    self.order.index(production.name)
                    if production.name in self.order
                    else len(self.order)
                )
                matches.append(
                    (rank, ContextRule(match=Match(part), styles=styles_of(production.attributes, production.name)))
                )
            else:  # transparent, and one expression's worth of matching
                matches.append(
                    (len(self.order), ContextRule(match=Match(part), styles=list(styles)))
                )

        matches.sort(key=lambda ranked: ranked[0])
        return _without_duplicate_rules(
            pushes + [rule for _, rule in matches],
            self.classifier.find_rule,
        )

    def with_transparent_calls_expanded(self, parts: list[Rule]) -> list[Rule]:
        r"""The parts with every transparent call replaced by what it holds.

        A part reached through the line splitter is already atomic, but one taken
        straight from an alternative — `d Atom = Number / Skipped / \( Expr \)`
        — may still name a macro standing for several rules, and each of them
        wants its own class.
        """
        out: list[Rule] = []
        for part in parts:
            production = self._production_called_by(part)
            if (
                production is not None
                and self.classifier.role_of(production) == INLINE
                and not self.line_splitter.matchable_as_one_rule(part)
            ):
                split = self.line_splitter.split_at_line_breaks(production.rule)
                out.extend(
                    self.with_transparent_calls_expanded(split.matched_on_this_line)
                )
            else:
                out.append(part)
        return out

    def made_to_consume_input(self, part: Rule) -> Rule | None:
        """A part that must match something, or None when it cannot be made to.

        A rule matching nothing makes no progress, and a highlighter trying it at
        every position would never move on. But a part is often nullable only
        because it is optional where it stands — `( WS )?` between two items —
        and the run of whitespace it wraps is exactly the rule the context
        wants, so the optionality is dropped rather than the rule.
        """
        if not can_match_empty(part, self.classifier.find_rule):
            return part
        if isinstance(part, Repetition) and part.minimum == 0:
            body = self.made_to_consume_input(part.body)
            if body is not None:
                return Repetition(
                    body, 1, part.maximum, "+" if part.marker == "*" else ""
                )
        if isinstance(part, Choice):
            options = [
                tight
                for option in part.options
                if (tight := self.made_to_consume_input(option)) is not None
            ]
            if options:
                return options[0] if len(options) == 1 else Choice(options, part.symbol)
        return None

    def span_rules(
        self, production: Production, styles: list[str]
    ) -> list[ContextRule]:
        """The rules entering a span, and the rules its short alternatives give.

        `d Atom = Number / \\( Expr \\)` brackets with one alternative and matches
        a token with the other, so the context that reached it needs both. A
        line span may be entered by several characters — `|` and `/` both open
        an alternative line — and each becomes a rule of its own.
        """
        rules: list[ContextRule] = []
        brackets = self.classifier.brackets_of(production)
        inner = self.span_context(production)

        if brackets is not None:
            (opening, opening_styles), _ = brackets
            rules.append(
                ContextRule(
                    match=Match(
                        _character_rule(opening),
                        word_boundary=is_word_character(opening),
                    ),
                    styles=opening_styles or styles_of(production.attributes, production.name),
                    push=inner,
                    region=production.name,
                )
            )
        else:
            for opening, opening_styles in self.classifier.line_openings_of(production):
                rules.append(
                    ContextRule(
                        match=Match(
                            _character_rule(opening),
                            word_boundary=is_word_character(opening),
                        ),
                        styles=opening_styles or styles_of(production.attributes, production.name),
                        push=inner,
                    )
                )

        # Whatever the production also matches without bracketing anything.
        short = [
            parts[0]
            for alternative in production.alternatives
            if len(parts := merged_top_level_parts(alternative)) == 1
        ]
        rules.extend(self.rules_for_production(short, styles))
        return rules

    def span_context(self, production: Production) -> str:
        """The context a span's body is read in, built once per production."""
        found = self.spans.get(production.name)
        if found is not None:
            return found
        brackets = self.classifier.brackets_of(production)
        styles = styles_of(production.attributes, production.name)
        bodies: list[Rule] = []
        for parts in self.classifier.spanning_alternatives(production):
            # Everything between the opening and, for a bracketing span, the
            # closing character; a line span keeps everything after its opening.
            bodies.append(sequence_rule(list(parts[1:-1] if brackets else parts[1:])))
        name = self.context_for(
            bodies,
            production.name,
            styles,
            depth=0,
            escapable=brackets is None,
            pushed=True,
        )

        context = self.machine.contexts[name]
        if brackets is not None:
            _, (closing, closing_styles) = brackets
            closer = ContextRule(
                match=Match(_character_rule(closing)),
                styles=closing_styles or styles,
                pop=1,
                region=production.name,
            )
            # The closing character comes first, so nothing else may eat it. Two
            # places reaching the same span share its context, and it needs the
            # rule only once.
            if not any(
                _matches_and_acts_the_same(rule, closer) for rule in context.rules
            ):
                context.rules.insert(0, closer)
        self.spans[production.name] = name
        if brackets is None and context.line_end == STAY:
            # A line role of a single line ends where its line does. One that
            # carries on — a definition and its alternative lines — leaves
            # through the chain instead, and keeps the context that chain names.
            context.line_end = POP
        return name

    # -- reading a part ----------------------------------------------------

    def _production_called_by(self, part: Rule) -> Production | None:
        """The production a part calls, when it is nothing but a call."""
        if isinstance(part, Reference):
            return self.classifier.production_named(part.name)
        return None


def _matches_and_acts_the_same(one: ContextRule, other: ContextRule) -> bool:
    """Whether two rules match the same text and do the same thing with it."""
    return (
        state_key_of(one.match.rule) == state_key_of(other.match.rule)
        and one.match.look_ahead == other.match.look_ahead
        and one.match.word_boundary == other.match.word_boundary
        and one.push == other.push
        and one.pop == other.pop
        and one.styles == other.styles
    )


def _without_duplicate_rules(
    rules: list[ContextRule], find_rule: FindRule
) -> list[ContextRule]:
    """Drop the rules a context already has.

    Several parts of a grammar reach the same terminal — every alternative of a
    group closes with the same bracket — and a context gains nothing from being
    told twice. Two rules are the same when they match the same text and do the
    same thing with it.
    """
    seen: set[tuple] = set()
    out: list[ContextRule] = []
    for rule in rules:
        pattern = regex_of(rule.match.rule, find_rule) or state_key_of(
            rule.match.rule
        )
        key = (
            pattern,
            rule.match.look_ahead,
            rule.match.word_boundary,
            rule.push,
            rule.pop,
            tuple(rule.styles),
        )
        if key not in seen:
            seen.add(key)
            out.append(rule)
    return out


def _production_name_of_chain(name: str) -> str:
    """The production a chain of line contexts was named after.

    Each further line of a role is named `…Line`, so the production is what is
    left once those are taken off.
    """
    while name.endswith("Line"):
        name = name[: -len("Line")]
    return name or "File"


def _state_key_of_tails(tails: list[Rule]) -> str:
    """What identifies a state: the leftovers it holds, however they were found."""
    return "|".join(sorted(state_key_of(tail) for tail in tails))


#: Where a rule the machine invented came from. It is not in any file, and
#: nothing reports it, but every node carries a span and this is a valid one.
_NOWHERE = Span(Position(0, 1, 1), Position(0, 1, 1))


def _text_item(text: str) -> Item:
    """An item spelling the given text, for a rule the machine builds itself."""
    return Item(span=_NOWHERE, parts=[Text(span=_NOWHERE, value=text)])


def _character_rule(char: str) -> Rule:
    """A rule matching one fixed character."""
    return MacroCall(macro=CHARACTER, item=_text_item(char))


def _any_character() -> Rule:
    """A rule matching any one character, for a look-ahead that only pops.

    MGFF has no negated set, so "anything" is spelled as the union of the
    categories — which is every character a line may hold.
    """
    return MacroCall(macro=CHARACTER_SET, item=_text_item(_ANYTHING))


#: Every character that can begin something, as a character set spells it.
#: Whitespace is left out on purpose: a chained line context is left by what its
#: line *starts* with, and an indent starts nothing.
_ANYTHING = "Letter|Mark|Number|Punctuation|Symbol"
