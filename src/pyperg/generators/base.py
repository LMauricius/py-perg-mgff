"""The interface every generator backend implements.

A backend is handed the grammar as it was written (the file's `Scope`, Part 2)
and decides for itself how far to read it. There are two usual depths, and a
backend may mix them:

- **As written.** `Scope.walk`, `Scope.own_sources` and `Scope.own_subscopes`
  give every scope and `d` line once, where it was written;
  `mgff.systems.attributes` reads their `>` lines. Nothing is expanded, so a
  macro carrying parameters is still a macro. A documentation backend reads this.
- **Resolved.** `resolveGrammar(fileScope, name, self.macros())` gives the
  `GrammarModel`: one production table per target, every call read into a rule
  tree, every macro carrying parameters expanded where it is called. A backend
  generating a matcher (a parser, a highlighter, an expression) reads this, and
  the rule-tree walks of `generators.utils` work on it.

Resolution is the backend's call rather than the command line's because the
macros in force while resolving (`macros()`) are the backend's to choose.

A backend says what it generates and writes nothing itself: `files` returns the
text of every file by relative path, and `generate` hands them to
`utils.text.output.write_files`, which keeps them inside the output directory.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from ..mgff.common.order import rule_tree_macro_order
from ..mgff.semantics.macros import Macro, MacroDefinition
from ..mgff.semantics.scope import Scope
from .utils.text.output import GeneratedFiles, write_files


class Generator(ABC):
    """A backend turning a parsed grammar into output files.

    The backend resolves the file scope itself: what a scope means (and which
    macros are in force while reading it) is the backend's to decide.
    Backends are instantiated without arguments and are stateless between runs.
    """

    #: The name the backend is selected by on the command line.
    name: str = ""

    #: One line shown by `pyperg generate --list`.
    description: str = ""

    @abstractmethod
    def files(self, fileScope: Scope, name: str) -> GeneratedFiles:
        """The generated files: each one's path relative to the output directory,
        and its text. Touches no file system.

        `name` names the grammar, normally the source file it came from.

        Raises `GeneratorError` when the grammar uses something the backend
        cannot express.
        """

    def generate(self, fileScope: Scope, name: str, out_dir: Path) -> list[Path]:
        """Write the generated files under `out_dir` and return their paths.

        Override only for output `files` cannot describe (something that is not
        text, say); the paths must then be confined to `out_dir` by the backend.
        """
        return write_files(out_dir, self.files(fileScope, name))

    def extra_macros(self) -> list[MacroDefinition]:
        """The macros this backend recognises besides the common ones.

        A backend that gives a shape a meaning of its own — a capture group, say
        — returns its definition here, and reads the calls back as a `MacroCall`
        naming it. Where they sit in the order is settled by `rule_tree_macro_order`:
        above every name, alongside `( R )+`.
        """
        return []

    def macros(self) -> list[Macro]:
        """The definitions in force while `resolveGrammar` reads for this backend."""
        return rule_tree_macro_order(self.extra_macros())
