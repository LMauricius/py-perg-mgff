"""Reading items as rule trees, whatever the trees are then filed into.

Reading an item is the same walk every time: its signature is matched against
the macros in force, top to bottom, and the first definition that does not
decline produces the node. That walk knows nothing of targets, production tables
or phases, so it lives here on its own, as **`RuleReader`**, and a model is built
by subclassing it.

A reader leaves two decisions to its subclass, because they are the two places
where "what a grammar means" stops being MGFF's business and becomes a model's:

    link(source)                 what a call of a definition *without* parameters
                                 becomes. A model filing productions answers with
                                 a `Reference`; one inlining everything could
                                 answer with the definition's own rule.
    find_definition(sig, scope)  where a name is looked up. The default is the
                                 scope chain, which is all MGFF promises; a model
                                 letting one target see another widens it.

A definition *carrying* parameters is not a decision: a mixfix macro has no body
of its own to point at, so its call is substituted where it stands, and the
depth limit is what stops one that expands into itself.

`rule_tree_factory` is the other half of the arrangement. The parser files every
`d` line as a definition before any reader exists, so what such a definition
produces cannot be captured then. The factory builds a `produce_call` that asks
the reader *making the call*, which arrives in the `CallContext`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import cast

from ...diagnostics.errors import SemanticError
from ..common.rules import Choice, Rule, Sequence
from ..itemizing.cst import Group, Item, items_in_group, render_item
from ..semantics.expand import expand_alternatives
from ..semantics.macros import Macro, MacroDefinition, ProduceCall, ScopeLookupPoint
from ..semantics.scope import MacroSource, Scope, signature_of
from .context import CallContext

#: How deep a mixfix macro may expand before it is called recursive.
MAX_EXPANSION_DEPTH = 64


def rule_tree_factory(source: MacroSource) -> ProduceCall:
    """What a call of one of the grammar's own `d` definitions produces.

    Handed to `semantics.parse`. Built while the file is parsed, long before any
    reader exists, so the reader to use arrives with the call rather than being
    captured here. One parsed file can therefore be read by several readers.
    """

    def produce_call(context: CallContext, **arguments: object) -> object:
        return context.resolver.produce_defined_macro_call(source, context, arguments)

    return produce_call


def rule_of_alternatives(alternatives: list[Rule], choice_symbol: str | None) -> Rule:
    """Several alternatives as one rule; a single one is returned unwrapped.

    `choice_symbol` is None while a definition has one alternative, and `/`
    (order-based) is what a choice falls back to when nothing said otherwise.
    """
    if len(alternatives) == 1:
        return alternatives[0]
    return Choice(list(alternatives), choice_symbol or "/")


class RuleReader(ABC):
    """Reads items into rule trees through an ordered list of macros.

    Stateless apart from the macros in force, so one reader serves any number of
    scopes. It is also the `DefinitionResolver` a `CallContext` carries: the
    grammar's own definitions call back into `produce_defined_macro_call`.
    """

    def __init__(self, macros: list[Macro]) -> None:
        #: The order an item is matched against; see `mgff.common.order`.
        self.macros = macros

    # -- the two decisions a model makes -------------------------------------

    @abstractmethod
    def link(self, source: MacroSource) -> Rule:
        """The rule standing for a call of a definition without parameters.

        Asked instead of reading the definition's body in place, so a recursive
        grammar terminates: the body is read once, by whoever files it.
        """

    def find_definition(self, signature: str, scope: Scope) -> MacroDefinition | None:
        """The grammar's definition a signature names, seen from a scope.

        The scope chain, innermost first. Override to make more visible.
        """
        return scope.find_definition(signature)

    # -- item to rule --------------------------------------------------------

    def rule_for_items(self, items: list[Item], scope: Scope, depth: int = 0) -> Rule:
        """A run of items as one rule, unwrapped when there is only one."""
        rules = [self.rule_for_item(item, scope, depth) for item in items]
        return rules[0] if len(rules) == 1 else Sequence(rules)

    def rule_for_item(self, item: Item, scope: Scope, depth: int = 0) -> Rule:
        """One item as a rule, read through the macros in force.

        They are tried in order, and the first definition that does not decline
        wins. An item every one of them declines calls nothing that is in force
        here, which is what an unknown name is.
        """
        signature = signature_of(item)
        for macro in self.macros:
            selected = macro.shape.match(signature)
            if selected is None:
                continue
            # `ScopeLookupPoint` is a place in the order rather than a macro: its
            # shape only filters the item, and the grammar's own definitions are
            # consulted there.
            definition = (
                self.find_definition(signature, scope)
                if isinstance(macro, ScopeLookupPoint)
                else macro
            )
            if definition is None:
                continue
            # `selected` belongs to the pattern that chose the macro, which for a
            # `ScopeLookupPoint` is the filter rather than the definition's own
            # pattern. The two differ for a prefix scope (`Util_pair` is found
            # under that key while the definition's pattern is the `pair` it was
            # written as), so a definition reached by name reads the item alone
            # and never touches the match.
            arguments = definition.shape.extract_arguments(item, selected)
            rule = self.call_macro(definition.produce_call, arguments, scope, depth)
            if rule is not None:
                return rule
        raise SemanticError(f"unknown name {render_item(item)!r}", item.span)

    def call_macro(
        self,
        produce_call: ProduceCall,
        arguments: dict[str, object],
        scope: Scope,
        depth: int,
    ) -> Rule | None:
        """Call a definition, with the rules among its arguments read first.

        A group is a rule, so it is read before the call is made and a macro
        such as `( R )+` never touches the reader. Anything else is passed on as
        it was extracted (the items filling a mixfix macro's slot, say, which are
        substituted into its body rather than read where they stand).

        A definition returning None declines the call, and the order moves on to
        the next macro: `9-0` is no character set, so it goes on to be read as a
        name and reported as an unknown one.
        """
        read = {
            name: self.read_argument(value, scope, depth)
            for name, value in arguments.items()
        }
        context = CallContext(scope=scope, depth=depth, resolver=self)
        return cast("Rule | None", produce_call(context, **read))

    def read_argument(self, value: object, scope: Scope, depth: int) -> object:
        """A group (or a list of groups) as the rule it holds; anything else unchanged."""
        if isinstance(value, Group):
            return self.rule_for_items(items_in_group(value), scope, depth)
        if isinstance(value, list) and all(isinstance(one, Group) for one in value):
            return [
                self.rule_for_items(items_in_group(one), scope, depth) for one in value
            ]
        return value

    # -- what a `d` definition produces --------------------------------------

    def produce_defined_macro_call(
        self, source: MacroSource, context: CallContext, arguments: dict[str, object]
    ) -> Rule:
        """A call of one of the grammar's own definitions.

        One without parameters is linked rather than read in place; one carrying
        parameters is expanded where it is called.
        """
        if source.matches_nothing:
            raise SemanticError(
                f"{source.name!r} is a list of attributes and matches nothing",
                source.span,
            )
        if not source.parameters:
            return self.link(source)
        return self.expand(
            source,
            cast("dict[str, list[Item]]", arguments),
            context.scope,
            context.depth,
        )

    def expand(
        self,
        source: MacroSource,
        bindings: dict[str, list[Item]],
        scope: Scope,
        depth: int,
    ) -> Rule:
        """A call of a definition carrying parameters, substituted and read.

        `bindings` are the items filling each parameter's slot. The expansion is
        read in the *calling* scope: the arguments were written there, and the
        body's own names resolve outward all the same.
        """
        if depth >= MAX_EXPANSION_DEPTH:
            raise SemanticError(
                f"expansion of {source.name!r} is too deep; "
                "a macro with parameters may not expand into itself",
                source.span,
            )
        alternatives = [
            self.rule_for_items(option, scope, depth + 1)
            for option in expand_alternatives(source.options, bindings)
        ]
        return rule_of_alternatives(alternatives, source.choice_symbol)
