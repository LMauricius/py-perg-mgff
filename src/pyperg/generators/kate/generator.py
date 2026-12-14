"""A backend writing a KDE syntax definition.

The output is the XML format Kate, KWrite and KDevelop read for syntax
highlighting, and the same format pandoc's skylighting reads for fenced code
blocks. See `Docs/kate-generator.md` for what the grammar has to look like and
what each attribute does.
"""

from __future__ import annotations

from ...mgff.semantics.scope import Scope
from ...mgff.systems.grammar import GrammarModel, resolveGrammar
from ..base import Generator
from ..utils.text.emit import Emitter
from ..utils.text.naming import safe_file_name
from ..utils.text.output import GeneratedFiles
from ..utils.attributes.settings import language_name, setting_value
from ..utils.text.xmlwrite import Element
from .contexts import ContextBuilder

#: The version of Kate's format the output declares.
KATE_VERSION = "5.79"

_HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE language SYSTEM "language.dtd">'


class KateGenerator(Generator):
    """Writes one KDE syntax definition, covering `Lex` and `Parse`."""

    name = "kate"
    description = "write a KDE/Kate syntax definition, also read by pandoc"

    def files(self, fileScope: Scope, name: str) -> GeneratedFiles:
        model = resolveGrammar(fileScope, name, self.macros())
        # The grammar names itself, and that name reaches a path: it is reduced
        # to what a file may be called, so the file keeps a readable name.
        return {f"{safe_file_name(self.language_name(model))}.xml": self.render(model)}

    # -- naming ------------------------------------------------------------

    def language_name(self, model: GrammarModel) -> str:
        """What the highlighted language is called; see `utils.attributes.settings`."""
        return language_name(model.attributes, model.name)

    # -- rendering ---------------------------------------------------------

    def render(self, model: GrammarModel) -> str:
        """Render the syntax definition without touching the file system."""
        builder = ContextBuilder(model)
        builder.build()
        contexts, item_data_elements, lists = builder.built_elements()

        root = self.language_element(model)
        highlighting = root.child("highlighting")
        highlighting.children.extend(lists)
        highlighting.child("contexts").children.extend(contexts)
        highlighting.child("itemDatas").children.extend(item_data_elements)
        self.general_element(root, model)

        out = Emitter()
        out.write_line(_HEADER)
        root.write(out)
        return out.render()

    def language_element(self, model: GrammarModel) -> Element:
        """The root element, carrying everything Kate files the language under."""
        name = self.language_name(model)
        attributes = {
            "name": name,
            "version": setting_value(model.attributes, "version", "1"),
            "kateversion": setting_value(model.attributes, "kateversion", KATE_VERSION),
            "section": setting_value(model.attributes, "section", "Sources"),
            "extensions": setting_value(
                model.attributes, "extensions", f"*.{name.lower()}"
            ),
            "mimetype": setting_value(model.attributes, "mimetype", None),
            "author": setting_value(model.attributes, "author", None),
            "license": setting_value(model.attributes, "license", None),
            "priority": setting_value(model.attributes, "priority", None),
        }
        return Element(
            "language",
            {key: value for key, value in attributes.items() if value is not None},
        )

    def general_element(self, root: Element, model: GrammarModel) -> None:
        """The `<general>` block, which is where keyword matching is tuned.

        MGFF has no spelling for case-insensitive matching, so keywords are
        case-sensitive unless the grammar says otherwise.
        """
        general = root.child("general")
        general.child(
            "keywords",
            casesensitive=setting_value(model.attributes, "casesensitive", "1"),
            weakDeliminator=setting_value(model.attributes, "weakDeliminator", None),
            additionalDeliminator=setting_value(
                model.attributes, "additionalDeliminator", None
            ),
        )
