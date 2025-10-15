from __future__ import annotations

from dataclasses import is_dataclass, fields
from enum import Enum
from typing import Any


def to_serializable(value: Any) -> Any:
    if is_dataclass(value):
        d = {}
        for f in fields(value):
            d[f.name] = to_serializable(getattr(value, f.name))
        d["__type__"] = value.__class__.__name__
        return d
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, list):
        return [to_serializable(v) for v in value]
    if isinstance(value, set):
        return sorted([to_serializable(v) for v in value])
    if isinstance(value, dict):
        return {k: to_serializable(v) for k, v in value.items()}
    return value


