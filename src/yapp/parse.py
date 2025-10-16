"""Backward compatible facade for :mod:`yapp.parser`."""

from __future__ import annotations

from .parser.api import ParserOptions, ParseResult, RegexParser, parse_pattern, parse_regex

__all__ = [
    "ParserOptions",
    "ParseResult",
    "RegexParser",
    "parse_pattern",
    "parse_regex",
]
