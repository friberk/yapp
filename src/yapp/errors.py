from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PCREError(Exception):
    message: str
    start: int | None = None
    end: int | None = None

    def __str__(self) -> str:  # pragma: no cover - trivial
        loc = f" at {self.start}-{self.end}" if self.start is not None else ""
        return f"{self.message}{loc}"


class PCRESemanticError(PCREError):
    pass


class UnknownGroupName(PCRESemanticError):
    pass


class UnknownGroupNumber(PCRESemanticError):
    pass


class InvalidConditional(PCRESemanticError):
    pass


class VariableLengthLookbehind(PCRESemanticError):
    pass


class InvalidCharacterClass(PCRESemanticError):
    pass


class DuplicateGroupName(PCRESemanticError):
    pass


class InvalidHexEscape(PCRESemanticError):
    pass


