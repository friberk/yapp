"""Core parsing pipeline components."""

from .builder import ASTBuilder
from .context import SemanticsContext
from .normalize import collapse_trivial_alternations
from .pipeline import PipelineStep, SemanticPipeline, default_pipeline

__all__ = [
    "ASTBuilder",
    "SemanticsContext",
    "SemanticPipeline",
    "PipelineStep",
    "default_pipeline",
    "collapse_trivial_alternations",
]
