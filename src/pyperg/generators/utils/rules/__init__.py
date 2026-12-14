"""Working on rule trees: nothing here knows what the trees are filed in.

A reference is followed through a `FindRule` (a name in, the rule it stands for
or None out), so these serve a resolved `GrammarModel` (through
`mgff.systems.rule_finder`), a hand-built table, or whatever a backend keeps.

    walk   traversal, rewriting, and the questions asked of one rule
    graph  the reference graph: reachability, recursion, ordering
    regex  rule trees and character sets as regular expressions
"""
