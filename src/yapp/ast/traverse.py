"""Traversal helpers for semantic PCRE ASTs.

This module provides visitor and transformer utilities modelled after
:mod:`python.ast`, allowing downstream consumers to inspect or mutate ASTs
produced by :func:`yapp.parse.parse_regex`.
"""

from __future__ import annotations

from typing import Dict, Iterable, Iterator, List, Tuple

from .nodes import (
    Alternation,
    CharacterClass,
    CharacterClassRange,
    Conditional,
    CondAssert,
    Group,
    LookAround,
    Node,
    Quantified,
    Regex,
    Sequence,
)

_CHILD_FIELDS: Dict[type, Tuple[str, ...]] = {
    Regex: ("alternation",),
    Alternation: ("branches",),
    Sequence: ("elements",),
    Quantified: ("atom", "quantifier"),
    CharacterClass: ("items",),
    CharacterClassRange: ("start", "end"),
    Group: ("content",),
    LookAround: ("content",),
    Conditional: ("condition", "yes", "no"),
    CondAssert: ("assertion",),
}


def iter_child_fields(node: Node) -> Iterator[Tuple[str, object]]:
    """Yield ``(field_name, value)`` pairs for each child container."""
    for field in _CHILD_FIELDS.get(type(node), ()):
        yield field, getattr(node, field)


def iter_child_nodes(node: Node) -> Iterator[Node]:
    """Iterate over direct child nodes of *node*."""
    for _, value in iter_child_fields(node):
        if value is None:
            continue
        if isinstance(value, list):
            for item in value:
                if isinstance(item, Node):
                    yield item
        elif isinstance(value, Node):
            yield value


class NodeVisitor:
    """Depth-first visitor for semantic ASTs.

    Subclass and override ``visit_<NodeName>`` methods. Return values from visit
    methods are ignored by default.
    """

    def visit(self, node: Node | None):
        if node is None:
            return None
        method = getattr(self, f"visit_{type(node).__name__}", self.generic_visit)
        return method(node)

    def generic_visit(self, node: Node):
        for child in iter_child_nodes(node):
            self.visit(child)
        return None


class NodeTransformer(NodeVisitor):
    """Generic AST transformer that can rewrite nodes in-place.

    Returning ``None`` from a ``visit_<NodeName>`` method will remove that node
    from its parent list. Returning a list of nodes replaces the original node
    with the new sequence (list replacements are only supported for list-valued
    fields).
    """

    def generic_visit(self, node: Node):
        for field in _CHILD_FIELDS.get(type(node), ()):
            value = getattr(node, field)
            if isinstance(value, list):
                new_items: List[object] = []
                for item in value:
                    if isinstance(item, Node):
                        result = self.visit(item)
                        if result is None:
                            continue
                        if isinstance(result, list):
                            for new_node in result:
                                if not isinstance(new_node, Node):
                                    raise TypeError(
                                        f"Cannot insert non-node value {new_node!r} into list field '{field}'."
                                    )
                            new_items.extend(result)
                        else:
                            if not isinstance(result, Node):
                                raise TypeError(
                                    f"Cannot replace node {item!r} with non-node value {result!r}."
                                )
                            new_items.append(result)
                    else:
                        new_items.append(item)
                setattr(node, field, new_items)
            elif isinstance(value, Node):
                new_node = self.visit(value)
                if isinstance(new_node, list):
                    raise TypeError(
                        f"Cannot replace field '{field}' containing a single node with a list."
                    )
                if new_node is not None and not isinstance(new_node, Node):
                    raise TypeError(
                        f"Cannot replace node {value!r} with non-node value {new_node!r}."
                    )
                setattr(node, field, new_node)
        return node


__all__ = [
    "NodeVisitor",
    "NodeTransformer",
    "iter_child_fields",
    "iter_child_nodes",
]
