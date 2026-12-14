"""The html backend: which macros get a file, and where it goes."""

from pathlib import Path

import pytest

from pyperg.diagnostics.errors import GeneratorError
from pyperg.generators.html import HtmlGenerator
from pyperg.mgff.itemizing.itemizer import itemize_text
from pyperg.mgff.systems import parse, rule_tree_factory

PREFIX = Path(__file__).parent / "fixtures" / "prefix.mgff"


def scope_of_text(text: str):
    return parse(itemize_text(text, "<test>"), rule_tree_factory)


def test_every_macro_without_parameters_is_listed_once_where_it_was_written():
    root = scope_of_text(PREFIX.read_text(encoding="utf-8"))
    listed = [str(path) for path, _ in HtmlGenerator().iterate(root)]
    assert listed == ["Util/pair", "Util/Inner/list", "Parse/Expr"]


def test_a_name_reaching_the_file_system_stays_inside_the_output_directory():
    root = scope_of_text("p .. (\n  d + = a\n)\n")
    assert [str(path) for path, _ in HtmlGenerator().iterate(root)] == [
        "DotDot/Plus"
    ]


def test_only_documented_macros_are_rendered(tmp_path):
    undocumented = scope_of_text("d A = a\n")
    assert HtmlGenerator().generate(undocumented, "<test>", tmp_path) == []
    documented = scope_of_text("d A = a\n  > doc\n")
    with pytest.raises(GeneratorError, match="does not render"):
        HtmlGenerator().generate(documented, "<test>", tmp_path)
    assert not list(tmp_path.iterdir())
