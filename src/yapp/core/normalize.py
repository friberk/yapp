"""Normalization helpers invoked after the main semantic passes."""

from __future__ import annotations

from typing import List, Optional, Union

from ..ast.nodes import (
    Alternation,
    Element,
    Group,
    LookAround,
    Conditional,
    Quantified,
    Regex,
)


def collapse_trivial_alternations(ast: Regex) -> None:
    """Collapse Alternation nodes that have a single branch into the branch's Sequence.

    This mutates the AST in place. After collapsing, fields such as
    `Regex.alternation` or `Group.content` may hold a Sequence instead of an
    Alternation.
    """

    def collapse_alt(node: Union[Alternation, any]):
        # If already a Sequence (e.g., previously collapsed), still recurse into its elements
        if isinstance(node, Alternation):
            # First collapse children inside each branch
            for seq in node.branches:
                seq.elements = [collapse_in_element(e) for e in seq.elements]
            if len(node.branches) == 1:
                return node.branches[0]
            return node
        return node

    def collapse_in_element(el: Element) -> Element:
        if isinstance(el, Group):
            el.content = collapse_alt(el.content)
            return el
        if isinstance(el, LookAround):
            el.content = collapse_alt(el.content)
            return el
        if isinstance(el, Conditional):
            el.yes = collapse_alt(el.yes)
            if el.no is not None:
                el.no = collapse_alt(el.no)
            return el
        if isinstance(el, Quantified):
            el.atom = collapse_in_element(el.atom)
            return el
        return el

    # start from root
    ast.alternation = collapse_alt(ast.alternation)

