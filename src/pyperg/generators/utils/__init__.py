"""Helpers shared by the generator backends.

Nothing here knows about a particular output language, and the front end never
imports from this package, so the dependency runs one way only.

The helpers are grouped by **what they need to know about a grammar**, least
first. A module may import from its own group and from the groups above it in
this list, never from one below; a backend takes any subset.

    text        nothing: writing lines, XML, names, files
    attributes  `Attributes` alone: settings, styles, classes, streams
    rules       rule trees and a `FindRule`: walks, graphs, regular expressions
    model       the resolved `GrammarModel`: phases, the highlighting machine

Each group's own docstring lists its modules. Nothing is re-exported here: a
backend imports from the module that defines what it needs, so an import line
says which group, and therefore how much of the grammar, it depends on.
"""
