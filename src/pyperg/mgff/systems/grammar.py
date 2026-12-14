"""The resolved grammar handed to a rule-tree backend, and how it is resolved.

This is one **model** of a grammar, not the only possible one. It is shaped for
generating matchers phase by phase: every target becomes a flat table of
productions, and the targets form a line in which a later one may call the
productions of the earlier ones (a `Parse` naming the tokens of a `Lex`). A
reader wanting another shape (a graph of targets, everything inlined, no targets
at all) subclasses `reading.RuleReader` the way `_TargetResolver` does below and
files the rules wherever it likes; nothing outside this module depends on the
choices made here.

Nothing in the model refers to the concrete syntax any more. A production's
alternatives are **rule trees** (`mgff.common.rules`). Only `Reference` still
names something; every other node is self-contained, and a `MacroCall` keeps the
item it was written as, for whoever defined the macro that built it.

Which macros are in force is fixed before resolving starts, and is handed to
`resolveGrammar` rather than decided here: the common vocabulary of
`mgff.common`, plus whatever the chosen backend adds to it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from ...diagnostics.span import Span
from ..common.rules import Reference, Rule
from ..semantics.macros import Macro, MacroDefinition
from ..semantics.scope import MacroSource, Scope, TargetScope
from .attributes import Attributes, collect_attributes, collect_scope_attributes
from .reading import RuleReader, rule_of_alternatives


# -- the model -------------------------------------------------------------


@dataclass(slots=True)
class Production:
    """A macro a target treats as a matching rule."""

    name: str
    alternatives: list[Rule] = field(default_factory=list)
    choice_symbol: str | None = (
        None  # `/` order-based, `|` length-based, None if single
    )
    attributes: Attributes = field(default_factory=dict)
    span: Span | None = None
    #: The target the macro was written in, `""` when it is shared by all of
    #: them. A production reached across a target boundary keeps its origin, so
    #: a backend can tell a token apart from a rule of its own phase.
    origin: str = ""

    @property
    def rule(self) -> Rule:
        """The production's alternatives as one node."""
        return rule_of_alternatives(self.alternatives, self.choice_symbol)


@dataclass(slots=True)
class GrammarTarget:
    """One generation phase, typically `Lex` for tokens and `Parse` for grammar."""

    name: str
    productions: dict[str, Production] = field(default_factory=dict)
    #: The `>` lines at the target's top, describing the phase itself. What a
    #: phase runs after, and what it runs over, is said here — MGFF names no
    #: phase and no order, so it is the generator that reads them.
    attributes: Attributes = field(default_factory=dict)


@dataclass(slots=True)
class GrammarModel:
    """The whole resolved grammar."""

    name: str
    targets: list[GrammarTarget] = field(default_factory=list)
    #: The macros written outside every target, resolved as a target of their
    #: own. A grammar generating one thing needs no phases at all, and a backend
    #: such as the regular-expression one reads only this.
    globals: GrammarTarget = field(default_factory=lambda: GrammarTarget(name=""))
    #: The `>` lines at the top of the file, describing the grammar itself. This
    #: is where a backend reads settings such as the generated language's name.
    attributes: Attributes = field(default_factory=dict)

    def target(self, name: str) -> GrammarTarget | None:
        """One target by name, or None when the grammar has no such phase."""
        return next((target for target in self.targets if target.name == name), None)


def rule_finder(productions: Mapping[str, Production]) -> Callable[[str], Rule | None]:
    """A name-to-rule lookup over a production table, for the rule-tree utilities.

    The walks in `generators.utils` follow a reference by name and read nothing
    but the rule it stands for, so they ask for this rather than for the model.
    The table is read at call time, not copied: a backend rewriting a production
    later (a phase's terminals, a removed left recursion) is seen as it now is.
    """

    def find_rule(name: str) -> Rule | None:
        production = productions.get(name)
        return None if production is None else production.rule

    return find_rule


# -- resolution ------------------------------------------------------------


def resolveGrammar(fileScope: Scope, name: str, macros: list[Macro]) -> GrammarModel:
    """Read a parsed file as the model a rule-tree backend generates from.

    `fileScope` must have been parsed with `reading.rule_tree_factory`. `name`
    names the grammar, normally the source file it came from.

    `macros` are the definitions in force, and they are asked for rather than
    assumed: nothing in MGFF says what `( R )+` means, so the vocabulary is the
    generator's to choose. `mgff.common.rule_tree_macro_order` builds the usual one.
    """
    model = GrammarModel(name=name)
    # Earlier targets stay visible to later ones: MGFF leaves the decision to
    # the generator, and a `Parse` naming the tokens of a `Lex` is the usual
    # arrangement (Appendix A writes `d Factor = Number / Ident / \( Expr \)`).
    earlier_targets: list[TargetScope] = []
    for target_name, target_scope in fileScope.targets.items():
        model.targets.append(
            resolve_target(macros, target_name, target_scope, earlier_targets)
        )
        earlier_targets.append(target_scope)
    # The file scope resolves on its own, and after the targets: its macros see
    # nothing but each other, since a scope is searched outwards only.
    model.globals = resolve_target(macros, "", fileScope, [])
    model.attributes = collect_scope_attributes(fileScope)
    return model


def resolve_target(
    macros: list[Macro],
    name: str,
    scope: Scope,
    earlier_targets: list[TargetScope],
) -> GrammarTarget:
    """Resolve every production one scope owns or reaches, as one target.

    The file scope is resolved through this too, under the empty name, which is
    what a grammar written without targets amounts to. `earlier_targets` are the
    targets whose definitions this one may call besides its own scope chain.
    """
    target = GrammarTarget(name=name, attributes=collect_scope_attributes(scope))
    resolver = _TargetResolver(macros, target, earlier_targets)
    # Seed with the macros written directly in the scope; references then pull
    # in whatever else they reach, including macros shared outside it. A macro
    # carrying parameters is not seeded: its body is written in terms of names
    # only a call supplies, so it means nothing until one is made.
    for source in list(scope.sources.values()):
        if not source.matches_nothing and not source.parameters:
            resolver.require_production(source)
    resolver.resolve_pending()
    return target


def _enclosing_target_scope(source: MacroSource) -> TargetScope | None:
    """The target a macro was written in, or None when it is shared by all."""
    scope: Scope | None = source.scope
    while scope is not None:
        if isinstance(scope, TargetScope):
            return scope
        scope = scope.parent
    return None


class _TargetResolver(RuleReader):
    """Builds one target's production table, following references as it goes.

    This is where the model's two policies live: a definition without parameters
    is *filed* as a production and called by `Reference`, and a name the scope
    chain does not hold is looked for in the targets resolved before this one.
    """

    def __init__(
        self,
        macros: list[Macro],
        target: GrammarTarget,
        earlier_targets: list[TargetScope],
    ) -> None:
        super().__init__(macros)
        self.target = target
        self.earlier_targets = earlier_targets
        #: The productions registered and not yet read, oldest first.
        self.pending_productions: list[tuple[str, MacroSource]] = []
        #: Which name each macro was filed under, so a second reference to the
        #: same macro reuses it instead of renaming it. Sources compare by
        #: identity, so the same `d` line is the same key however it is reached.
        self.production_names: dict[MacroSource, str] = {}

    # -- the reader's two decisions ------------------------------------------

    def link(self, source: MacroSource) -> Rule:
        """A reference to the production the definition is filed as."""
        return Reference(self.require_production(source))

    def find_definition(self, signature: str, scope: Scope) -> MacroDefinition | None:
        """The scope chain first, then the targets resolved before this one.

        A target keeps its macros to itself as far as MGFF is concerned; letting
        a later target see an earlier one is this model's policy.
        """
        definition = scope.find_definition(signature)
        if definition is not None:
            return definition
        for previous in reversed(self.earlier_targets):
            if signature in previous.macros:
                return previous.macros[signature]
        return None

    # -- filing productions --------------------------------------------------

    def require_production(self, source: MacroSource) -> str:
        """Register a macro as a production of this target and return its name."""
        if source in self.production_names:
            return self.production_names[source]
        name = self.production_name(source)
        self.production_names[source] = name
        # Reserve the name before reading the body, so a self-reference finds it.
        defining = _enclosing_target_scope(source)
        self.target.productions[name] = Production(
            name=name,
            span=source.span,
            origin=defining.name if defining is not None else "",
        )
        self.pending_productions.append((name, source))
        return name

    def resolve_pending(self) -> None:
        """Read every registered macro, and everything they reach."""
        while self.pending_productions:
            name, source = self.pending_productions.pop(0)
            production = self.target.productions[name]
            production.choice_symbol = source.choice_symbol
            production.attributes = collect_attributes(source)
            production.alternatives = [
                self.rule_for_items(option, source.scope) for option in source.options
            ]

    def production_name(self, source: MacroSource) -> str:
        """A macro's name, relative to the target it was defined in.

        `Lex` calls its own `Int` by that name and so does a later target, since
        a name that resolves locally is never the one reached across a target
        boundary. A prefix scope contributes `Util_pair`, and a macro shared
        outside every target keeps its bare name. Only a genuine clash (the
        same name defined in two targets and both reached here) falls back to
        qualifying it.
        """
        defining = _enclosing_target_scope(source)
        own = defining.qualified_name if defining is not None else ""
        qualified = source.scope.qualified_name
        name = qualified[len(own) :] + source.signature
        if name not in self.target.productions:
            return name
        # Qualifying is what tells two targets' macros of one name apart. It is
        # a name like any other, so it is counted on until it is free: filing a
        # production under a name already taken would lose the other one.
        return self._unused_production_name(qualified + source.signature)

    def _unused_production_name(self, wanted: str) -> str:
        """A name this target has not filed a production under yet."""
        name, counter = wanted, 2
        while name in self.target.productions:
            name = f"{wanted}{counter}"
            counter += 1
        return name
