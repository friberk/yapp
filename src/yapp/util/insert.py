"""Grammar-aware regex insertion utilities.

This module provides the :func:`insert` function for inserting PCRE constructs
into existing patterns in a semantically correct way.
"""

from __future__ import annotations

import copy
import random
import re
from dataclasses import dataclass
from typing import List, Literal, Optional, Union

from ..ast.nodes import (
    Alternation,
    Anchor,
    AnchorType,
    Backref,
    BacktrackControl,
    BacktrackControlKind,
    Callout,
    CharacterClass,
    ClassShorthand,
    ClassShorthandNode,
    Dot,
    Element,
    ExtendedUnicodeChar,
    Flag,
    Group,
    InlineOptions,
    LimitOption,
    LimitType,
    Literal as LiteralNode,
    LiteralKind,
    LookAround,
    LookKind,
    NamedBackref,
    NewlineConvention,
    NewlineOption,
    OneDataUnit,
    OptimizationControl,
    OptimizationOption,
    Quantified,
    Quantifier,
    QuantifierMode,
    Regex,
    ResetStartMatch,
    ScriptRun,
    Sequence,
    StartOption,
    SubroutineRef,
    UTFMode,
    UTFOption,
    WordBoundary,
)
from ..ast.serialize import regex_to_pattern
from ..ast.traverse import NodeVisitor
from ..parse import parse_regex
from .construct import ConstructCategory, classify_construct


class InsertError(Exception):
    """Base exception for insertion errors."""

    pass


class InvalidConstructError(InsertError):
    """The construct is not recognized or cannot be inserted."""

    pass


class NoValidPositionError(InsertError):
    """No valid insertion position could be found."""

    pass


@dataclass
class InsertionPoint:
    """Represents a valid insertion position in the AST."""

    sequence: Sequence
    index: int
    element: Optional[Element] = None


class GroupCounter(NodeVisitor):
    """Counts capturing groups in an AST."""

    def __init__(self):
        self.count = 0

    def visit_Group(self, node: Group):
        if node.capturing:
            self.count += 1
        self.generic_visit(node)


class BackrefRenumberer(NodeVisitor):
    """Renumbers backreferences by an offset."""

    def __init__(self, offset: int):
        self.offset = offset

    def visit_Backref(self, node: Backref):
        node.index += self.offset

    def visit_Group(self, node: Group):
        if node.capturing and node.index is not None:
            node.index += self.offset
        self.generic_visit(node)


def _count_capturing_groups(ast: Regex) -> int:
    """Count the number of capturing groups in the AST."""
    counter = GroupCounter()
    counter.visit(ast)
    return counter.count


def _renumber_backrefs(ast: Regex, offset: int) -> None:
    """Renumber all backreferences in the AST by the given offset."""
    renumberer = BackrefRenumberer(offset)
    renumberer.visit(ast)


def _find_top_level_sequences(ast: Regex) -> List[Sequence]:
    """Find all top-level sequences (direct branches of the root alternation)."""
    sequences = []
    if isinstance(ast.alternation, Alternation):
        for branch in ast.alternation.branches:
            if isinstance(branch, Sequence):
                sequences.append(branch)
    elif isinstance(ast.alternation, Sequence):
        sequences.append(ast.alternation)
    return sequences


def _find_unquantified_atoms(
    sequences: List[Sequence], strategy: str
) -> List[InsertionPoint]:
    """Find atoms that can receive quantifiers."""
    points = []
    for seq in sequences:
        for i, elem in enumerate(seq.elements):
            # Skip already quantified elements
            if isinstance(elem, Quantified):
                continue
            # Skip anchors and other non-quantifiable elements
            if isinstance(
                elem,
                (
                    Anchor,
                    WordBoundary,
                    InlineOptions,
                    BacktrackControl,
                    ResetStartMatch,
                ),
            ):
                continue
            points.append(InsertionPoint(sequence=seq, index=i, element=elem))

    if strategy == "first":
        return points[:1] if points else []
    elif strategy == "last":
        return points[-1:] if points else []
    elif strategy == "random":
        return [random.choice(points)] if points else []
    return points  # "all"


def _find_insertion_positions(
    sequences: List[Sequence], strategy: str
) -> List[InsertionPoint]:
    """Find valid positions for inserting atoms/anchors/modifiers."""
    points = []
    for seq in sequences:
        # Insert at the end of each sequence
        points.append(InsertionPoint(sequence=seq, index=len(seq.elements)))

    if strategy == "first":
        return points[:1] if points else []
    elif strategy == "last":
        return points[-1:] if points else []
    elif strategy == "random":
        return [random.choice(points)] if points else []
    return points


def _find_wrappable_elements(
    sequences: List[Sequence], strategy: str
) -> List[InsertionPoint]:
    """Find elements that can be wrapped in groups/lookarounds."""
    points = []
    for seq in sequences:
        for i, elem in enumerate(seq.elements):
            # Skip anchors and inline options
            if isinstance(elem, (InlineOptions, BacktrackControl)):
                continue
            points.append(InsertionPoint(sequence=seq, index=i, element=elem))

    if strategy == "first":
        return points[:1] if points else []
    elif strategy == "last":
        return points[-1:] if points else []
    elif strategy == "random":
        return [random.choice(points)] if points else []
    return points


def _parse_quantifier(construct: str) -> Quantifier:
    """Parse a quantifier string into a Quantifier node."""
    mode = QuantifierMode.GREEDY
    base = construct

    if construct.endswith("?") and len(construct) > 1 and construct[-2] != "{":
        mode = QuantifierMode.LAZY
        base = construct[:-1]
    elif construct.endswith("+") and len(construct) > 1 and construct[-2] != "{":
        mode = QuantifierMode.POSSESSIVE
        base = construct[:-1]

    if base == "*":
        return Quantifier(minimum=0, maximum=None, mode=mode)
    elif base == "+":
        return Quantifier(minimum=1, maximum=None, mode=mode)
    elif base == "?":
        return Quantifier(minimum=0, maximum=1, mode=mode)
    elif base.startswith("{"):
        # Parse {n}, {n,}, {n,m}
        inner = base[1:-1]
        if "," in inner:
            parts = inner.split(",")
            minimum = int(parts[0]) if parts[0] else 0
            maximum = int(parts[1]) if parts[1] else None
        else:
            minimum = int(inner)
            maximum = minimum
        return Quantifier(minimum=minimum, maximum=maximum, mode=mode)

    raise ValueError(f"Cannot parse quantifier: {construct}")


def _parse_start_option(construct: str) -> StartOption:
    """Parse a start option construct into a StartOption node."""
    mapping = {
        "(*CR)": NewlineOption(convention=NewlineConvention.CR),
        "(*LF)": NewlineOption(convention=NewlineConvention.LF),
        "(*CRLF)": NewlineOption(convention=NewlineConvention.CRLF),
        "(*ANYCRLF)": NewlineOption(convention=NewlineConvention.ANYCRLF),
        "(*ANY)": NewlineOption(convention=NewlineConvention.ANY),
        "(*NUL)": NewlineOption(convention=NewlineConvention.NUL),
        "(*BSR_ANYCRLF)": NewlineOption(convention=NewlineConvention.BSR_ANYCRLF),
        "(*BSR_UNICODE)": NewlineOption(convention=NewlineConvention.BSR_UNICODE),
        "(*UTF)": UTFOption(mode=UTFMode.UTF),
        "(*UTF8)": UTFOption(mode=UTFMode.UTF8),
        "(*UTF16)": UTFOption(mode=UTFMode.UTF16),
        "(*UTF32)": UTFOption(mode=UTFMode.UTF32),
        "(*UCP)": UTFOption(mode=UTFMode.UCP),
        "(*NO_START_OPT)": OptimizationOption(control=OptimizationControl.NO_START_OPT),
        "(*NO_AUTO_POSSESS)": OptimizationOption(
            control=OptimizationControl.NO_AUTO_POSSESS
        ),
    }

    if construct in mapping:
        return mapping[construct]

    # Parse limit options
    limit_match = re.match(r"\(\*LIMIT_(HEAP|MATCH|DEPTH)=(\d+)\)", construct)
    if limit_match:
        limit_type_map = {
            "HEAP": LimitType.HEAP,
            "MATCH": LimitType.MATCH,
            "DEPTH": LimitType.DEPTH,
        }
        return LimitOption(
            limit_type=limit_type_map[limit_match.group(1)],
            value=int(limit_match.group(2)),
        )

    raise ValueError(f"Unknown start option: {construct}")


def _parse_anchor(construct: str) -> Anchor:
    """Parse an anchor construct into an Anchor node."""
    mapping = {
        "^": AnchorType.CARET,
        "$": AnchorType.DOLLAR,
        r"\A": AnchorType.START_OF_SUBJECT,
        r"\Z": AnchorType.END_OF_SUBJECT_Z,
        r"\z": AnchorType.ABSOLUTE_END_OF_SUBJECT,
        r"\G": AnchorType.PREVIOUS_MATCH,
    }
    if construct in mapping:
        return Anchor(kind=mapping[construct])
    if construct == r"\b":
        return WordBoundary(negative=False)
    if construct == r"\B":
        return WordBoundary(negative=True)
    raise ValueError(f"Unknown anchor: {construct}")


def _parse_atom(construct: str) -> Element:
    """Parse an atom construct into an Element node."""
    if construct == ".":
        return Dot()

    shorthand_map = {
        r"\d": ClassShorthand.DECIMAL_DIGIT,
        r"\D": ClassShorthand.NOT_DECIMAL_DIGIT,
        r"\w": ClassShorthand.WORD_CHAR,
        r"\W": ClassShorthand.NOT_WORD_CHAR,
        r"\s": ClassShorthand.WHITE_SPACE,
        r"\S": ClassShorthand.NOT_WHITE_SPACE,
        r"\h": ClassShorthand.HORIZONTAL_WHITE_SPACE,
        r"\H": ClassShorthand.NOT_HORIZONTAL_WHITE_SPACE,
        r"\v": ClassShorthand.VERTICAL_WHITE_SPACE,
        r"\V": ClassShorthand.NOT_VERTICAL_WHITE_SPACE,
        r"\R": ClassShorthand.NEWLINE_SEQUENCE,
        r"\N": ClassShorthand.NOT_NEWLINE,
    }

    if construct in shorthand_map:
        return ClassShorthandNode(shorthand=shorthand_map[construct])

    if construct == r"\X":
        return ExtendedUnicodeChar()
    if construct == r"\C":
        return OneDataUnit()
    if construct == r"\K":
        return ResetStartMatch()

    # Unicode property
    if construct.startswith(r"\p{") or construct.startswith(r"\P{"):
        is_negated = construct[1] == "P"
        prop_name = construct[3:-1]
        shorthand = (
            ClassShorthand.NOT_PROPERTY if is_negated else ClassShorthand.PROPERTY
        )
        return ClassShorthandNode(shorthand=shorthand, property_name=prop_name)

    # Hex escape
    if construct.startswith(r"\x"):
        return LiteralNode(value=construct, kind=LiteralKind.HEX)

    # Octal brace escape
    if construct.startswith(r"\o{"):
        return LiteralNode(value=construct, kind=LiteralKind.OCTAL)

    # Control character
    if re.match(r"^\\c[A-Za-z]$", construct):
        return LiteralNode(value=construct, kind=LiteralKind.QUOTED)

    # Single literal character or escaped literal
    if len(construct) == 1:
        return LiteralNode(value=construct, kind=LiteralKind.RAW)
    if len(construct) == 2 and construct[0] == "\\":
        return LiteralNode(value=construct, kind=LiteralKind.RAW)

    raise ValueError(f"Unknown atom: {construct}")


def _parse_modifier(construct: str) -> InlineOptions:
    """Parse an inline modifier construct into an InlineOptions node."""
    # Extract flags from (?flags) or (?flags-unflags)
    inner = construct[2:-1]  # Remove (? and )

    flag_map = {
        "i": Flag.I,
        "J": Flag.J,
        "m": Flag.M,
        "s": Flag.S,
        "U": Flag.U,
        "x": Flag.X,
    }

    set_flags = set()
    unset_flags = set()

    if "-" in inner:
        set_part, unset_part = inner.split("-", 1)
    else:
        set_part = inner
        unset_part = ""

    for char in set_part:
        if char in flag_map:
            set_flags.add(flag_map[char])

    for char in unset_part:
        if char in flag_map:
            unset_flags.add(flag_map[char])

    return InlineOptions(set_flags=set_flags, unset_flags=unset_flags)


def _parse_backtrack_control(construct: str) -> BacktrackControl:
    """Parse a backtrack control construct."""
    mapping = {
        "(*ACCEPT)": BacktrackControlKind.ACCEPT,
        "(*FAIL)": BacktrackControlKind.FAIL,
        "(*F)": BacktrackControlKind.FAIL,
        "(*COMMIT)": BacktrackControlKind.COMMIT,
    }

    if construct in mapping:
        return BacktrackControl(kind=mapping[construct])

    # Parse with optional name
    for kind_name, kind in [
        ("MARK", BacktrackControlKind.MARK),
        ("PRUNE", BacktrackControlKind.PRUNE),
        ("SKIP", BacktrackControlKind.SKIP),
        ("THEN", BacktrackControlKind.THEN),
    ]:
        pattern = rf"^\(\*{kind_name}(?::([^)]+))?\)$"
        match = re.match(pattern, construct)
        if match:
            name = match.group(1) if match.group(1) else None
            return BacktrackControl(kind=kind, name=name)

    raise ValueError(f"Unknown backtrack control: {construct}")


def _create_group_wrapper(construct: str, content: Element) -> Group:
    """Create a group wrapping the given content."""
    # Wrap the element in a sequence and alternation
    seq = Sequence(elements=[content])
    alt = Alternation(branches=[seq])

    if construct == "(":
        return Group(content=alt, capturing=True)
    elif construct == "(?:":
        return Group(content=alt, capturing=False)
    elif construct == "(?>":
        return Group(content=alt, capturing=False, atomic=True)
    elif construct == "(?|":
        return Group(content=alt, capturing=False, branch_reset=True)
    else:
        # Named group
        name_match = re.match(r"^\(\?(?:<|')([a-zA-Z_][a-zA-Z0-9_]*)(?:>|')$", construct)
        if name_match:
            return Group(content=alt, capturing=True, name=name_match.group(1))
        name_match = re.match(
            r"^\(\?P<([a-zA-Z_][a-zA-Z0-9_]*)>$", construct
        )
        if name_match:
            return Group(content=alt, capturing=True, name=name_match.group(1))

    raise ValueError(f"Unknown group wrapper: {construct}")


def _create_lookaround_wrapper(construct: str, content: Element) -> LookAround:
    """Create a lookaround wrapping the given content."""
    seq = Sequence(elements=[content])
    alt = Alternation(branches=[seq])

    kind_map = {
        "(?=": LookKind.AHEAD_POSITIVE,
        "(?!": LookKind.AHEAD_NEGATIVE,
        "(?<=": LookKind.BEHIND_POSITIVE,
        "(?<!": LookKind.BEHIND_NEGATIVE,
    }

    if construct not in kind_map:
        raise ValueError(f"Unknown lookaround: {construct}")

    return LookAround(kind=kind_map[construct], content=alt)


def _create_script_run_wrapper(construct: str, content: Element) -> ScriptRun:
    """Create a script run wrapping the given content."""
    seq = Sequence(elements=[content])
    alt = Alternation(branches=[seq])

    atomic = construct in ("(*asr:", "(*atomic_script_run:")
    return ScriptRun(content=alt, atomic=atomic)


def _insert_start_option(ast: Regex, construct: str) -> str:
    """Insert a start option at the beginning of the pattern."""
    option = _parse_start_option(construct)
    ast.start_options.append(option)
    return regex_to_pattern(ast)


def _insert_quantifier(
    ast: Regex, construct: str, strategy: str
) -> str:
    """Insert a quantifier onto unquantified atoms."""
    sequences = _find_top_level_sequences(ast)
    points = _find_unquantified_atoms(sequences, strategy)

    if not points:
        raise NoValidPositionError(
            f"No unquantified atoms found for quantifier: {construct}"
        )

    quantifier = _parse_quantifier(construct)

    # Process in reverse order to preserve indices
    for point in reversed(points):
        atom = point.element
        quantified = Quantified(atom=copy.deepcopy(atom), quantifier=quantifier)
        point.sequence.elements[point.index] = quantified

    return regex_to_pattern(ast)


def _insert_atom(ast: Regex, construct: str, strategy: str) -> str:
    """Insert an atom at the end of sequences."""
    sequences = _find_top_level_sequences(ast)
    points = _find_insertion_positions(sequences, strategy)

    if not points:
        raise NoValidPositionError(f"No valid position for atom: {construct}")

    atom = _parse_atom(construct)

    for point in reversed(points):
        point.sequence.elements.insert(point.index, copy.deepcopy(atom))

    return regex_to_pattern(ast)


def _insert_anchor(ast: Regex, construct: str, strategy: str) -> str:
    """Insert an anchor at the appropriate position."""
    sequences = _find_top_level_sequences(ast)

    anchor = _parse_anchor(construct)

    # Anchors like ^, \A, \b go at the start, $ goes at the end
    if construct in ("^", r"\A", r"\G", r"\b", r"\B"):
        # Insert at start of each sequence
        if strategy == "first":
            if sequences:
                sequences[0].elements.insert(0, anchor)
        elif strategy == "last":
            if sequences:
                sequences[-1].elements.insert(0, anchor)
        elif strategy == "random":
            if sequences:
                random.choice(sequences).elements.insert(0, anchor)
        else:  # "all"
            for seq in sequences:
                seq.elements.insert(0, copy.deepcopy(anchor))
    else:
        # Insert at end of each sequence
        points = _find_insertion_positions(sequences, strategy)
        for point in reversed(points):
            point.sequence.elements.insert(point.index, copy.deepcopy(anchor))

    return regex_to_pattern(ast)


def _insert_modifier(ast: Regex, construct: str, strategy: str) -> str:
    """Insert an inline modifier."""
    sequences = _find_top_level_sequences(ast)

    modifier = _parse_modifier(construct)

    # Modifiers typically go at the start
    if strategy == "first":
        if sequences:
            sequences[0].elements.insert(0, modifier)
    elif strategy == "last":
        if sequences:
            sequences[-1].elements.insert(0, modifier)
    elif strategy == "random":
        if sequences:
            random.choice(sequences).elements.insert(0, modifier)
    else:  # "all"
        for seq in sequences:
            seq.elements.insert(0, copy.deepcopy(modifier))

    return regex_to_pattern(ast)


def _insert_group_wrapper(
    ast: Regex, construct: str, strategy: str
) -> str:
    """Wrap elements in a group."""
    sequences = _find_top_level_sequences(ast)
    points = _find_wrappable_elements(sequences, strategy)

    if not points:
        raise NoValidPositionError(f"No elements to wrap with group: {construct}")

    for point in reversed(points):
        wrapped = _create_group_wrapper(construct, copy.deepcopy(point.element))
        point.sequence.elements[point.index] = wrapped

    return regex_to_pattern(ast)


def _insert_lookaround(ast: Regex, construct: str, strategy: str) -> str:
    """Wrap elements in a lookaround."""
    sequences = _find_top_level_sequences(ast)
    points = _find_wrappable_elements(sequences, strategy)

    if not points:
        raise NoValidPositionError(f"No elements to wrap with lookaround: {construct}")

    for point in reversed(points):
        wrapped = _create_lookaround_wrapper(construct, copy.deepcopy(point.element))
        point.sequence.elements[point.index] = wrapped

    return regex_to_pattern(ast)


def _insert_script_run(ast: Regex, construct: str, strategy: str) -> str:
    """Wrap elements in a script run."""
    sequences = _find_top_level_sequences(ast)
    points = _find_wrappable_elements(sequences, strategy)

    if not points:
        raise NoValidPositionError(f"No elements to wrap with script run: {construct}")

    for point in reversed(points):
        wrapped = _create_script_run_wrapper(construct, copy.deepcopy(point.element))
        point.sequence.elements[point.index] = wrapped

    return regex_to_pattern(ast)


def _insert_backtrack_control(
    ast: Regex, construct: str, strategy: str
) -> str:
    """Insert a backtrack control verb."""
    sequences = _find_top_level_sequences(ast)
    points = _find_insertion_positions(sequences, strategy)

    if not points:
        raise NoValidPositionError(f"No valid position for: {construct}")

    control = _parse_backtrack_control(construct)

    for point in reversed(points):
        point.sequence.elements.insert(point.index, copy.deepcopy(control))

    return regex_to_pattern(ast)


def _insert_backref(ast: Regex, construct: str, strategy: str) -> str:
    """Insert a backreference with auto-renumbering."""
    existing_groups = _count_capturing_groups(ast)

    # Parse the backref number
    backref_match = re.match(r"^\\([1-9])$", construct)
    if backref_match:
        ref_num = int(backref_match.group(1))
    else:
        # Try other backref formats
        g_match = re.match(r"^\\g\{(-?\d+)\}$", construct)
        if g_match:
            ref_num = int(g_match.group(1))
            if ref_num < 0:
                # Relative backref - resolve to absolute
                ref_num = existing_groups + ref_num + 1
        else:
            # Named backref - just append it
            sequences = _find_top_level_sequences(ast)
            points = _find_insertion_positions(sequences, strategy)
            if not points:
                raise NoValidPositionError(f"No valid position for: {construct}")

            # Parse the named backref
            name_match = re.match(r"^\\k[<'{]([a-zA-Z_][a-zA-Z0-9_]*)[>'}]$", construct)
            if name_match:
                backref = NamedBackref(name=name_match.group(1))
                for point in reversed(points):
                    point.sequence.elements.insert(point.index, copy.deepcopy(backref))
                return regex_to_pattern(ast)

            raise ValueError(f"Cannot parse backref: {construct}")

    # Check if we need to add dummy groups
    if ref_num > existing_groups:
        # Add dummy groups at the start
        sequences = _find_top_level_sequences(ast)
        if sequences:
            for i in range(ref_num - existing_groups):
                dummy_literal = LiteralNode(value=".", kind=LiteralKind.RAW)
                dummy_seq = Sequence(elements=[Dot()])
                dummy_alt = Alternation(branches=[dummy_seq])
                dummy_group = Group(content=dummy_alt, capturing=True)
                sequences[0].elements.insert(0, dummy_group)

    # Add the backref at the end
    sequences = _find_top_level_sequences(ast)
    points = _find_insertion_positions(sequences, strategy)

    if not points:
        raise NoValidPositionError(f"No valid position for: {construct}")

    backref = Backref(index=ref_num)
    for point in reversed(points):
        point.sequence.elements.insert(point.index, copy.deepcopy(backref))

    return regex_to_pattern(ast)


def _insert_cc_wrapper(ast: Regex, construct: str, strategy: str) -> str:
    """Wrap an element in a character class."""
    sequences = _find_top_level_sequences(ast)
    points = _find_wrappable_elements(sequences, strategy)

    if not points:
        raise NoValidPositionError(
            f"No elements to wrap with character class: {construct}"
        )

    negated = construct == "[^"

    for point in reversed(points):
        elem = point.element
        # Only wrap compatible elements (literals, shorthands)
        if isinstance(elem, LiteralNode):
            cc = CharacterClass(negated=negated, items=[copy.deepcopy(elem)])
            point.sequence.elements[point.index] = cc
        elif isinstance(elem, ClassShorthandNode):
            cc = CharacterClass(negated=negated, items=[copy.deepcopy(elem)])
            point.sequence.elements[point.index] = cc
        elif isinstance(elem, Dot):
            # Can't put . in a character class meaningfully
            continue
        else:
            # Skip non-compatible elements
            continue

    return regex_to_pattern(ast)


def insert(
    r1: str,
    r2: str,
    insert_strategy: Literal["first", "last", "all", "random"] = "first",
) -> str:
    """Insert a regex construct into a pattern in a grammar-aware way.

    This function inserts the construct `r2` into the pattern `r1` at
    semantically valid positions determined by the construct type and
    insertion strategy.

    :param r1: The base regex pattern.
    :param r2: The construct to insert (e.g., "*", "(?:", "\\d", "^").
    :param insert_strategy: Where to insert:
        - "first": Insert at the first valid position
        - "last": Insert at the last valid position
        - "all": Insert at all valid positions (top-level branches only)
        - "random": Insert at a random valid position
    :returns: The modified pattern string.
    :raises InvalidConstructError: If r2 is not a recognized construct.
    :raises NoValidPositionError: If no valid insertion position exists.

    Examples::

        >>> insert("abc", "*")  # Add quantifier to first unquantified atom
        'a*bc'

        >>> insert("abc", "(?:", insert_strategy="first")  # Wrap first element
        '(?:a)bc'

        >>> insert("abc", "^")  # Add anchor at start
        '^abc'

        >>> insert("abc", "(*UTF)")  # Add start option
        '(*UTF)abc'

        >>> insert("abc", "(", insert_strategy="random")  # Wrap random element
        '(a)bc'  # or 'a(b)c' or 'ab(c)' - randomly chosen
    """
    if not r2:
        raise InvalidConstructError("Empty construct provided")

    category = classify_construct(r2)

    if category == ConstructCategory.INVALID:
        raise InvalidConstructError(f"Unrecognized construct: {r2}")

    # Parse the input pattern
    ast = parse_regex(r1)

    # Dispatch based on category
    if category == ConstructCategory.START_OPTION:
        return _insert_start_option(ast, r2)
    elif category == ConstructCategory.QUANTIFIER:
        return _insert_quantifier(ast, r2, insert_strategy)
    elif category == ConstructCategory.ATOM:
        return _insert_atom(ast, r2, insert_strategy)
    elif category == ConstructCategory.ANCHOR:
        return _insert_anchor(ast, r2, insert_strategy)
    elif category == ConstructCategory.MODIFIER:
        return _insert_modifier(ast, r2, insert_strategy)
    elif category == ConstructCategory.GROUP_WRAPPER:
        return _insert_group_wrapper(ast, r2, insert_strategy)
    elif category == ConstructCategory.LOOKAROUND:
        return _insert_lookaround(ast, r2, insert_strategy)
    elif category == ConstructCategory.SCRIPT_RUN:
        return _insert_script_run(ast, r2, insert_strategy)
    elif category == ConstructCategory.BACKTRACK_CONTROL:
        return _insert_backtrack_control(ast, r2, insert_strategy)
    elif category == ConstructCategory.BACKREF:
        return _insert_backref(ast, r2, insert_strategy)
    elif category == ConstructCategory.CC_WRAPPER:
        return _insert_cc_wrapper(ast, r2, insert_strategy)
    elif category == ConstructCategory.CONDITIONAL:
        raise InvalidConstructError(
            "Conditional insertion requires complete condition syntax"
        )
    else:
        raise InvalidConstructError(f"Unsupported construct category: {category}")


__all__ = [
    "insert",
    "InsertError",
    "InvalidConstructError",
    "NoValidPositionError",
]
