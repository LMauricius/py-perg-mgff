"""A backend writing one HTML snippet per documented macro.

Not implemented yet: the files to write are chosen, and what goes in them is not.

The grammar is read as it was written, not resolved into a model. A snippet
describes a macro the way its author wrote it, so the structure a resolver
flattens away (the prefix scopes, and the macros carrying parameters, which a
resolver expands at every call) is exactly what this backend wants to keep.

Three things set this backend apart from the others:

- **No start and no phases.** Every macro is read as a unit of its own, wherever
  it was written. Targets and prefix scopes only decide where its file goes.
- **`html(…)` and `doc` attributes.** A macro carrying `doc` gets a file; one
  carrying `html(…)` says what its snippet looks like, with its arguments and the
  macros it names rendered in turn. A macro without parameters and without
  `html(…)` is described by its expansion.
- **Many output files.** One per documented macro without parameters, under one
  directory per enclosing target and prefix scope, each name made an
  identifier: `<out>/Parse/Expr.html`, `<out>/Util/pair.html`. A macro with no
  alternatives and only attributes is a page of its own, which is how a page not
  tied to any rule of the language is written.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from ...diagnostics.errors import GeneratorError
from ...mgff.semantics.scope import MacroSource, Scope
from ...mgff.systems.attributes import collect_attributes
from ..base import Generator
from ..utils.text.output import GeneratedFiles
from ..utils.text.naming import safe_identifier

#: The attribute that asks for a file.
DOC_ATTRIBUTE = "doc"


def _scope_path(scope: Scope) -> Path:
    """The directories a scope's macros are written under, the file scope's first.

    Each name passes through `safe_identifier`: a grammar names its scopes
    freely, and a name reaching the file system must not be able to leave the
    output directory.
    """
    names: list[str] = []
    while scope.parent is not None:
        names.append(safe_identifier(scope.name, fallback="scope"))
        scope = scope.parent
    return Path(*reversed(names))


class HtmlGenerator(Generator):
    """Writes one HTML snippet per documented macro the grammar defines."""

    name = "html"
    description = "write an HTML snippet per documented macro (not implemented yet)"

    def files(self, fileScope: Scope, name: str) -> GeneratedFiles:
        return {
            f"{relative.as_posix()}.html": self.render(source) + "\n"
            for relative, source in self.iterate(fileScope)
            if DOC_ATTRIBUTE in collect_attributes(source)
        }

    def iterate(self, fileScope: Scope) -> Iterator[tuple[Path, MacroSource]]:
        """Every macro written without parameters, with the file path it gets.

        The path is relative and has no suffix: the enclosing targets and prefix
        scopes as directories, then the macro's own name. A macro absorbed by a
        prefix is listed once, where it was written.
        """
        for scope in fileScope.walk():
            directory = _scope_path(scope)
            for source in scope.own_sources().values():
                if not source.parameters:
                    yield directory / safe_identifier(source.name, fallback="macro"), source

    def render(self, source: MacroSource) -> str:
        """One macro as an HTML snippet."""
        raise GeneratorError("the 'html' backend does not render snippets yet")
