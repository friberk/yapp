"""Public API for parsing PCRE patterns into semantic ASTs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Sequence

from ..ast.nodes import Regex
from ..core.builder import ASTBuilder
from ..core.context import SemanticsContext
from ..core.normalize import collapse_trivial_alternations
from ..core.pipeline import PipelineStep, SemanticPipeline, default_pipeline


@dataclass
class ParserOptions:
    """Configuration for :func:`parse_regex`.

    Attributes
    ----------
    collapse_alternation:
        When ``True``, single-branch alternations are collapsed into
        :class:`~yapp.ast.nodes.Sequence` nodes to produce a minimal tree shape.
    pipeline:
        Custom :class:`~yapp.core.pipeline.SemanticPipeline` instance. When not
        provided, :func:`~yapp.core.pipeline.default_pipeline` is used.
    additional_steps:
        Optional iterable of extra :class:`~yapp.core.pipeline.PipelineStep`
        objects that will be executed after the main pipeline.
    """

    collapse_alternation: bool = False
    pipeline: Optional[SemanticPipeline] = None
    additional_steps: Sequence[PipelineStep] = field(default_factory=tuple)


@dataclass
class ParseResult:
    pattern: str
    ast: Regex

    def to_serializable(self) -> dict[str, object]:
        from ..ast.serialize import to_serializable as _to_serializable

        payload = {
            "pattern": self.pattern,
            "ast": _to_serializable(self.ast),
        }
        return payload


class RegexParser:
    """High-level entry point mirroring the reference parser architecture."""

    def __init__(self, options: ParserOptions | None = None):
        self._options = options or ParserOptions()

    @property
    def options(self) -> ParserOptions:
        return self._options

    def parse(
        self,
        pattern: str,
        *,
        options: ParserOptions | None = None,
    ) -> ParseResult:
        opts = options or self._options
        builder = ASTBuilder(pattern)
        ast = builder.build()

        ctx = SemanticsContext(pattern)
        pipeline = opts.pipeline or default_pipeline()

        pipeline.execute(ast, ctx)

        if opts.additional_steps:
            for extra in opts.additional_steps:
                extra.run(ast, ctx)

        if opts.collapse_alternation:
            collapse_trivial_alternations(ast)

        return ParseResult(pattern=pattern, ast=ast)


def parse_pattern(
    pattern: str,
    *,
    options: ParserOptions | None = None,
) -> ParseResult:
    parser = RegexParser(options=options)
    return parser.parse(pattern)


def parse_regex(pattern: str, options: ParserOptions | None = None) -> Regex:
    """Parse a PCRE pattern into a fully normalised AST."""

    return parse_pattern(pattern, options=options).ast
