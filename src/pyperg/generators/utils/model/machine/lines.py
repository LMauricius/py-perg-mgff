"""Reading a rule tree as lines: what appears on this one, what is left for the next.

A highlighter sees one line at a time, so a rule that spans lines has to be read
as a series of them. `LineSplitter` does that reading, and it is independent of
the rest of the machine: all it asks is which references are **transparent**,
that is, stand for nothing but the rule they name and are to be walked into.
Every other reference is a part in its own right and stops the walk.

That question is a `FindRule` (`rules.walk`) answering only for the transparent
names: the rule to walk into, or None for a name that is a part of its own (or
is unknown). The machine's `Classifier` supplies one; a caller with no notion of
roles may pass any lookup, down to `lambda name: None` for "follow nothing".
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .....mgff.common.rules import Choice, Reference, Repetition, Rule, Sequence
from ...rules.walk import (
    FindRule,
    merge_adjacent_literals,
    single_character,
    top_level_parts,
    walk_rule_tree,
)

# -- questions asked of one rule -------------------------------------------

#: A rule matching nothing at all, which is what is left of a line after its
#: newline has been read.
EMPTY = Sequence([])


def is_newline(node: Rule) -> bool:
    """Whether a node matches exactly one newline."""
    return single_character(node) == "\n"


def state_key_of(node: Rule | None) -> str:
    """A stable key for a rule tree, so two states that are alike are one state."""
    return "" if node is None else repr(node)


def merged_top_level_parts(node: Rule) -> list[Rule]:
    """A node's top-level parts, sequences merged and literal runs fused."""
    return merge_adjacent_literals(top_level_parts(node))


def can_reach_newline(node: Rule, find_transparent_rule: FindRule) -> bool:
    """Whether a node can reach a newline, transparent references included.

    A grammar naming its line break (`d NL = \\n`) hides one behind a reference,
    and a node that can reach one is never one rule's worth of matching.
    """
    return _can_reach_newline(node, find_transparent_rule, seen=frozenset())


def _can_reach_newline(
    node: Rule, find_transparent_rule: FindRule, seen: frozenset[str]
) -> bool:
    # `seen` holds the names on the path, so a cycle of transparent references
    # is walked once and then reported as reaching nothing new.
    for found in walk_rule_tree(node):
        if is_newline(found):
            return True
        if isinstance(found, Reference) and found.name not in seen:
            rule = find_transparent_rule(found.name)
            if rule is not None and _can_reach_newline(
                rule, find_transparent_rule, seen | {found.name}
            ):
                return True
    return False


# -- splitting a rule at its line breaks -----------------------------------


@dataclass(slots=True)
class LineSplit:
    """What a rule contributes to the line it starts on.

    `matched_on_this_line` is everything that may be matched before the line ends — a set, not
    a sequence, because a context tries its rules at every position and does not
    care in which order they were reached. `left_for_next_line` is what each line break
    inside the rule leaves for the next line, and `may_end_before_line_break` says whether the
    rule may be done before any line break, which is what lets the context that
    reached it carry on.

    Reading a rule this way is what keeps the walk linear: a sequence unions its
    head's parts with its tail's rather than enumerating every way the two could
    be divided between lines.
    """

    matched_on_this_line: list[Rule] = field(default_factory=list)
    left_for_next_line: list[Rule] = field(default_factory=list)
    may_end_before_line_break: bool = True


class LineSplitter:
    """Reads rule trees as lines: what appears now, and what is left over.

    A reference is followed only when `find_transparent_rule` answers for it;
    any other is a part in its own right, and stops the walk. Results are
    cached, since a grammar reaches the same subtree many times, so the lookup
    must give the same answers for as long as the splitter is used.
    """

    def __init__(self, find_transparent_rule: FindRule) -> None:
        self.find_transparent_rule = find_transparent_rule
        #: The split of each rule already read, by `state_key_of`.
        self.cache: dict[str, LineSplit] = {}

    def split_at_line_breaks(self, node: Rule) -> LineSplit:
        """What a node puts on this line, and what it leaves for the next."""
        key = state_key_of(node)
        found = self.cache.get(key)
        if found is None:
            self.cache[key] = found = self._split(node, seen=frozenset())
        return found

    # -- the walk ----------------------------------------------------------

    def _split(self, node: Rule, seen: frozenset[str]) -> LineSplit:
        if is_newline(node):
            # The line ends here, and nothing of this node is left over.
            return LineSplit(
                left_for_next_line=[EMPTY], may_end_before_line_break=False
            )
        if not self.crosses_line(node) and self.matchable_as_one_rule(node):
            return LineSplit(matched_on_this_line=[node])
        if isinstance(node, Sequence):
            return self._split_sequence(list(node.items), seen)
        if isinstance(node, Choice):
            return self._union_of_splits(
                [self._split(option, seen) for option in node.options]
            )
        if isinstance(node, Repetition):
            return self._split_repetition(node, seen)
        if isinstance(node, Reference):
            return self._split_reference(node, seen)
        return LineSplit(matched_on_this_line=[node])

    def _split_sequence(self, items: list[Rule], seen: frozenset[str]) -> LineSplit:
        """The head's line, plus the tail's when the head may end on this one."""
        if not items:
            return LineSplit()
        head, rest = items[0], items[1:]
        first = self._split(head, seen)
        # Whatever the head left over is followed by the rest of the sequence.
        line = LineSplit(
            matched_on_this_line=list(first.matched_on_this_line),
            left_for_next_line=[
                sequence_rule([left, *rest]) for left in first.left_for_next_line
            ],
            may_end_before_line_break=False,
        )
        if first.may_end_before_line_break:
            following = self._split_sequence(rest, seen)
            add_unseen(line.matched_on_this_line, following.matched_on_this_line)
            add_unseen(line.left_for_next_line, following.left_for_next_line)
            line.may_end_before_line_break = following.may_end_before_line_break
        return line

    def _split_repetition(self, node: Repetition, seen: frozenset[str]) -> LineSplit:
        """A repetition may stop before this line ends, or carry on past it.

        A further iteration adds the parts this one already did, so the union is
        the same; only the leftovers gain the repetition itself.
        """
        body = self._split(node.body, seen)
        return LineSplit(
            matched_on_this_line=list(body.matched_on_this_line),
            left_for_next_line=[
                sequence_rule([left, _with_minimum_dropped(node)])
                for left in body.left_for_next_line
            ],
            may_end_before_line_break=node.minimum == 0 or body.may_end_before_line_break,
        )

    def _split_reference(self, node: Reference, seen: frozenset[str]) -> LineSplit:
        """A transparent reference is walked into; any other is a part."""
        rule = self.find_transparent_rule(node.name)
        if rule is None:
            return LineSplit(matched_on_this_line=[node])
        if node.name in seen:
            # A cycle through transparent references: whatever it would
            # contribute is already being collected by the walk that reached it.
            return LineSplit()
        return self._split(rule, seen | {node.name})

    def _union_of_splits(self, lines: list[LineSplit]) -> LineSplit:
        """The union of several readings, as a choice between them is."""
        merged = LineSplit(may_end_before_line_break=False)
        for line in lines:
            add_unseen(merged.matched_on_this_line, line.matched_on_this_line)
            add_unseen(merged.left_for_next_line, line.left_for_next_line)
            merged.may_end_before_line_break = (
                merged.may_end_before_line_break or line.may_end_before_line_break
            )
        return merged

    # -- questions the walk asks -------------------------------------------

    def matchable_as_one_rule(
        self, node: Rule, seen: frozenset[str] = frozenset()
    ) -> bool:
        """Whether a node is one rule's worth of matching.

        A subtree naming nothing but transparent references is matched by a
        single expression, which is both cheaper and more readable than one rule
        per character it could match.

        A name already on the path reaches itself, and an expression does not
        recurse, so the answer there is no. That is also what stops the walk on
        a recursive grammar.
        """
        for found in walk_rule_tree(node):
            if isinstance(found, Reference):
                if found.name in seen:
                    return False
                rule = self.find_transparent_rule(found.name)
                if rule is None:
                    return False
                if not self.matchable_as_one_rule(rule, seen | {found.name}):
                    return False
        return True

    def crosses_line(self, node: Rule) -> bool:
        """Whether a node can reach a newline; see `can_reach_newline`."""
        return can_reach_newline(node, self.find_transparent_rule)


# -- putting leftovers together --------------------------------------------


def add_unseen(into: list[Rule], more: list[Rule]) -> None:
    """Add what is not there yet, keeping the order things were found in."""
    known = {state_key_of(node) for node in into}
    for node in more:
        if state_key_of(node) not in known:
            known.add(state_key_of(node))
            into.append(node)


def sequence_rule(items: list[Rule]) -> Rule:
    """A sequence of the items, unwrapped when there is only one."""
    items = [item for item in items if item is not EMPTY and item != EMPTY]
    if not items:
        return EMPTY
    return items[0] if len(items) == 1 else Sequence(items)


def _with_minimum_dropped(node: Repetition) -> Repetition:
    """The same repetition, with any minimum already satisfied."""
    return Repetition(node.body, 0, node.maximum, node.marker)
