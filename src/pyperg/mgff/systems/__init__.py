"""What a grammar means (Part 3): attributes, rule reading, and one resolved model.

    attributes  the `>` lines of a macro or a scope, read into `Attributes`
    context     what a macro is told about the call it is answering
    reading     `RuleReader`: items into rule trees, independent of any model
    grammar     `GrammarModel`: targets as production tables, and `resolveGrammar`

`parse` belongs to Part 2 and the rule kinds to `mgff.common`; both are
re-exported here because reading a file into a model needs all of them together.
"""

from ..common.rules import Choice, MacroCall, Reference, Repetition, Rule, Sequence
from ..semantics.parser import parse
from .attributes import (
    Attributes,
    collect_attributes,
    collect_scope_attributes,
    parse_attribute,
)
from .context import CallContext
from .grammar import (
    GrammarModel,
    GrammarTarget,
    Production,
    resolve_target,
    resolveGrammar,
    rule_finder,
)
from .reading import RuleReader, rule_of_alternatives, rule_tree_factory

__all__ = [
    "Attributes",
    "CallContext",
    "Choice",
    "GrammarModel",
    "GrammarTarget",
    "MacroCall",
    "Production",
    "Reference",
    "Repetition",
    "Rule",
    "RuleReader",
    "Sequence",
    "collect_attributes",
    "collect_scope_attributes",
    "parse",
    "parse_attribute",
    "resolve_target",
    "resolveGrammar",
    "rule_finder",
    "rule_of_alternatives",
    "rule_tree_factory",
]
