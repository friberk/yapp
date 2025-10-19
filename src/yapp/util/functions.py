"""Utility helpers for working with patterns."""

from __future__ import annotations

from ..ast.nodes import (
    Alternation,
    Group,
    Literal,
    Quantified,
    QuantifierMode,
    Regex,
    Sequence,
)
from ..errors import PCREError, PCRESemanticError
from ..parser import parse_regex


def is_k_regex(pattern: str) -> bool:
    """Return ``True`` if *pattern* is a Kleene regular expression.

    A K-regex contains only the constructs from Kleene's algebra:

    * literals (terminals)
    * concatenation (implicit)
    * disjunction ``|``
    * grouping parentheses
    * Kleene star ``*``

    Any other regex feature results in ``False``. Invalid PCRE patterns also
    yield ``False``.
    """

    try:
        ast = parse_regex(pattern)
    except (PCREError, PCRESemanticError):
        return False
    return _is_k_regex_ast(ast)


def _is_k_regex_ast(ast: Regex) -> bool:
    """Internal helper that checks a already-parsed AST."""

    def check_alternation(alt: Alternation) -> bool:
        return all(check_sequence(seq) for seq in alt.branches)

    def check_sequence(seq: Sequence) -> bool:
        for element in seq.elements:
            if isinstance(element, Literal):
                continue
            if isinstance(element, Group):
                if not validate_group(element):
                    return False
                continue
            if isinstance(element, Quantified):
                if not validate_quantified(element):
                    return False
                continue
            return False
        return True

    def validate_group(group: Group) -> bool:
        if group.atomic or group.branch_reset:
            return False
        if group.name is not None:
            return False
        if group.local_set_flags or group.local_unset_flags:
            return False
        if group.content is None:
            return False
        return check_alternation(group.content)

    def validate_quantified(node: Quantified) -> bool:
        q = node.quantifier
        if q.minimum != 0 or q.maximum is not None:
            return False
        if q.mode is not QuantifierMode.GREEDY:
            return False
        atom = node.atom
        if isinstance(atom, Literal):
            return True
        if isinstance(atom, Group):
            return validate_group(atom)
        return False

    return check_alternation(ast.alternation)
