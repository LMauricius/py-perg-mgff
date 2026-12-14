"""`pyperg check`: read a grammar and report its errors, generating nothing.

Parts 1 and 2 are checked; reading the items by shape is Part 3 and still to come.
"""

from __future__ import annotations

import argparse

from ...diagnostics.source import SourceFile
from ...mgff.semantics.parser import parse
from ...mgff.semantics.scope import Scope, TargetScope
from ...mgff.itemizing.itemizer import itemize
from .base import Command


def _count_macros_and_targets(root: Scope) -> tuple[int, int]:
    """The macros and targets written in a scope tree, each counted once."""
    scopes = list(root.walk())
    macros = sum(len(scope.own_sources()) for scope in scopes)
    targets = sum(isinstance(scope, TargetScope) for scope in scopes)
    return macros, targets


class CheckCommand(Command):
    name = "check"
    help = "validate a grammar without generating anything"

    def add_cli_arguments(self, cli_parser: argparse.ArgumentParser) -> None:
        cli_parser.add_argument("file", help="the MGFF file to check")

    def run(self, cli_args: argparse.Namespace) -> int:
        # Errors of either part are raised here and reported by `cli.main`.
        source = SourceFile.read_from_path(cli_args.file)
        root = parse(itemize(source))

        macros, targets = _count_macros_and_targets(root)
        print(f"{source.name}: ok, {macros} macros, {targets} targets")
        return 0
