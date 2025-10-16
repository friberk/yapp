"""Composable orchestration of semantic passes for the PCRE AST."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Protocol

from ..ast.nodes import Regex
from .context import SemanticsContext
from .passes import (
    compute_width,
    normalize_character_classes,
    number_captures,
    propagate_options,
    resolve_references,
    validate_character_range_order,
    validate_conditionals,
    validate_fallback_brace_quantifiers,
    validate_no_shorthand_in_ranges,
    validate_quantifier_range_order,
    validate_quantifier_stacking,
)


class Stage(Protocol):
    """Stage call signature that accepts both the AST and semantic context."""

    def __call__(self, ast: Regex, ctx: SemanticsContext) -> None:  # pragma: no cover - protocol
        ...


class StageWithoutContext(Protocol):
    """Stage call signature that only requires the AST."""

    def __call__(self, ast: Regex) -> None:  # pragma: no cover - protocol
        ...


@dataclass(frozen=True)
class PipelineStep:
    """Metadata describing a single pipeline invocation."""

    name: str
    fn: Callable[..., None]
    requires_context: bool = True

    def run(self, ast: Regex, ctx: Optional[SemanticsContext] = None) -> None:
        """Execute the step using the provided context if required."""
        if self.requires_context:
            if ctx is None:
                raise ValueError(f"Pipeline step '{self.name}' requires a context")
            self.fn(ast, ctx)
        else:
            self.fn(ast)


class SemanticPipeline:
    """Orchestrates semantic passes over the AST.

    Instances can be reused for multiple parse operations to keep configuration
    consistent. Custom pipelines may be supplied to add or remove validation
    steps, for example when experimenting with relaxed semantics.
    """

    def __init__(self, steps: Iterable[PipelineStep]):
        self._steps: List[PipelineStep] = list(steps)

    @property
    def steps(self) -> List[PipelineStep]:
        """Return the configured steps (read-only)."""
        return list(self._steps)

    def execute(
        self,
        ast: Regex,
        ctx: SemanticsContext | None = None,
    ) -> Regex:
        """Apply all configured passes to the AST."""
        for step in self._steps:
            step.run(ast, ctx)
        return ast


def default_pipeline() -> SemanticPipeline:
    """Return the canonical semantic pipeline used by :func:`parse_regex`."""

    return SemanticPipeline(
        [
            PipelineStep("number_captures", number_captures),
            PipelineStep("resolve_references", resolve_references),
            PipelineStep("validate_conditionals", validate_conditionals),
            PipelineStep("propagate_options", propagate_options),
            PipelineStep("normalize_character_classes", normalize_character_classes, requires_context=False),
            PipelineStep("validate_no_shorthand_in_ranges", validate_no_shorthand_in_ranges),
            PipelineStep("validate_quantifier_stacking", validate_quantifier_stacking),
            PipelineStep("validate_fallback_brace_quantifiers", validate_fallback_brace_quantifiers),
            PipelineStep("validate_quantifier_range_order", validate_quantifier_range_order),
            PipelineStep("validate_character_range_order", validate_character_range_order),
            PipelineStep("compute_width", compute_width, requires_context=False),
        ]
    )
