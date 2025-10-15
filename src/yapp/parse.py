from __future__ import annotations

from .ast.nodes import Regex
from .semantics.builder import ASTBuilder
from .semantics.context import SemanticsContext
from .semantics.passes import (
    number_captures,
    resolve_references,
    validate_conditionals,
    propagate_options,
    compute_width,
    normalize_character_classes,
    validate_quantifier_stacking,
    validate_fallback_brace_quantifiers,
    validate_quantifier_range_order,
    validate_character_range_order,
    validate_no_shorthand_in_ranges,
)
from .semantics.normalize import collapse_trivial_alternations


class ParserOptions:
    def __init__(self, collapse_alternation: bool = False):
        self.collapse_alternation = collapse_alternation


def parse_regex(pattern: str, options: ParserOptions | None = None) -> Regex:
    builder = ASTBuilder(pattern)
    ast = builder.build()

    ctx = SemanticsContext(pattern)
    number_captures(ast, ctx)
    resolve_references(ast, ctx)
    validate_conditionals(ast, ctx)
    propagate_options(ast, ctx)
    normalize_character_classes(ast)
    validate_no_shorthand_in_ranges(ast, ctx)
    validate_quantifier_stacking(ast, ctx)
    validate_fallback_brace_quantifiers(ast, ctx)
    validate_quantifier_range_order(ast, ctx)
    validate_character_range_order(ast, ctx)
    compute_width(ast)
    if options and options.collapse_alternation:
        collapse_trivial_alternations(ast)
    return ast


