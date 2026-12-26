"""A backend that writes the resolved grammar as text, for inspection."""

from __future__ import annotations

from pathlib import Path

from ...mgff.semantics.scope import Scope
from ...mgff.itemizing.cst import render_item
from ...mgff.systems.attributes import Attributes
from ...mgff.systems.grammar import GrammarModel, resolveGrammar
from ..base import Generator
from ..utils.text.output import GeneratedFiles


class DumpGenerator(Generator):
    """Writes one `.txt` file describing the targets and their productions."""

    name = "dump"
    description = "write the resolved grammar as plain text"

    def files(self, fileScope: Scope, name: str) -> GeneratedFiles:
        model = resolveGrammar(fileScope, name, self.macros())
        return {f"{Path(name).stem}.txt": self.render(model)}

    def render(self, model: GrammarModel) -> str:
        """Render the model without touching the file system."""
        lines = [f"grammar {model.name}"]
        if model.attributes:
            lines.append(f"  > {_render_attributes(model.attributes)}")
        for target in model.targets:
            lines.append(f"  target {target.name}")
            if target.attributes:
                lines.append(f"    > {_render_attributes(target.attributes)}")
            for production in target.productions.values():
                marker = production.choice_symbol or "="
                lines.append(f"    {production.name} ({len(production.alternatives)} alt, {marker})")
                if production.attributes:
                    lines.append(f"      > {_render_attributes(production.attributes)}")
        return "\n".join(lines) + "\n"


def _render_attributes(attributes: Attributes) -> str:
    """Attributes as they were written, arguments included."""
    return "  ".join(render_item(item) for items in attributes.values() for item in items)
