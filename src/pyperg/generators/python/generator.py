"""A backend emitting a Python lexer and parser.

Not implemented yet.
"""

from __future__ import annotations

from ...diagnostics.errors import GeneratorError
from ...mgff.semantics.scope import Scope
from ..base import Generator
from ..utils.text.output import GeneratedFiles


class PythonGenerator(Generator):
    """Emits a module per target, plus a package `__init__` tying them together."""

    name = "python"
    description = "emit a Python lexer and parser (not implemented yet)"

    def files(self, fileScope: Scope, name: str) -> GeneratedFiles:
        # 1. Emit the character sets and token rules of the `Lex` target.
        # 2. Emit one matcher function per production of the remaining targets,
        #    expanding calls on demand so recursive grammars terminate.
        # 3. Emit the package entry point and return every file.
        raise GeneratorError("the 'python' backend is not implemented yet")
