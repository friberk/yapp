from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional, Union, Set, Tuple


# --- Spans --------------------------------------------------------------------


@dataclass(frozen=True)
class Span:
    start: int
    end: int


# --- Enums --------------------------------------------------------------------


class QuantifierMode(Enum):
    GREEDY = auto()
    LAZY = auto()
    POSSESSIVE = auto()


class AnchorType(Enum):
    CARET = auto()  # ^
    DOLLAR = auto()  # $
    START_OF_SUBJECT = auto()  # \A
    END_OF_SUBJECT_OR_LINE = auto()  # $
    END_OF_SUBJECT_Z = auto()  # \Z
    ABSOLUTE_END_OF_SUBJECT = auto()  # \z
    PREVIOUS_MATCH = auto()  # \G


class PosixCharacterClassKind(Enum):
    ALNUM = "alnum"
    ALPHA = "alpha"
    ASCII = "ascii"
    BLANK = "blank"
    CNTRL = "cntrl"
    DIGIT = "digit"
    GRAPH = "graph"
    LOWER = "lower"
    PRINT = "print"
    PUNCT = "punct"
    SPACE = "space"
    UPPER = "upper"
    WORD = "word"
    XDIGIT = "xdigit"


class ClassShorthand(str, Enum):
    DECIMAL_DIGIT = "\\d"  # \d
    NOT_DECIMAL_DIGIT = "\\D"  # \D
    HORIZONTAL_WHITE_SPACE = "\\h"  # \h
    NOT_HORIZONTAL_WHITE_SPACE = "\\H"  # \H
    NOT_NEWLINE = "\\N"  # \N
    PROPERTY = "\\p{..}"  # \p{..}
    NOT_PROPERTY = "\\P{..}"  # \P{..}
    NEWLINE_SEQUENCE = "\\R"  # \R (variable width)
    WHITE_SPACE = "\\s"  # \s
    NOT_WHITE_SPACE = "\\S"  # \S
    VERTICAL_WHITE_SPACE = "\\v"  # \v
    NOT_VERTICAL_WHITE_SPACE = "\\V"  # \V
    WORD_CHAR = "\\w"  # \w
    NOT_WORD_CHAR = "\\W"  # \W


class DotMode(Enum):
    ANY_EXCEPT_NEWLINE = auto()


class Flag(Enum):
    I = auto()  # caseless
    J = auto()  # duplicate names
    M = auto()  # multiline
    S = auto()  # single line (dotall)
    U = auto()  # default ungreedy
    X = auto()  # extended (ignore whitespace)


class BacktrackControlKind(Enum):
    ACCEPT = auto()
    FAIL = auto()
    MARK = auto()
    COMMIT = auto()
    PRUNE = auto()
    SKIP = auto()
    THEN = auto()


class LookKind(Enum):
    AHEAD_POSITIVE = auto()
    AHEAD_NEGATIVE = auto()
    BEHIND_POSITIVE = auto()
    BEHIND_NEGATIVE = auto()


class SubroutineKind(Enum):
    RECURSE = auto()  # (?R)
    ABSOLUTE = auto()  # (?1)
    RELATIVE = auto()  # (?+1) / (?-1)
    NAMED = auto()  # (?&name) / \g<name> / \g'name'
    PYTHON_NAMED = auto()  # (?P>name)


# --- Core AST nodes ------------------------------------------------------------


@dataclass
class Node:
    span: Optional[Span] = None


@dataclass
class Regex(Node):
    alternation: "Alternation" = None  # type: ignore[assignment]


@dataclass
class Alternation(Node):
    branches: List["Sequence"] = field(default_factory=list)


@dataclass
class Sequence(Node):
    elements: List["Element"] = field(default_factory=list)


# --- Elements -----------------------------------------------------------------


@dataclass
class Quantifier(Node):
    minimum: int = 0
    maximum: Optional[int] = None  # None means unbounded
    mode: QuantifierMode = QuantifierMode.GREEDY


@dataclass
class Quantified(Node):
    atom: "Element" = None  # type: ignore[assignment]
    quantifier: Quantifier = None  # type: ignore[assignment]


@dataclass
class Dot(Node):
    mode: DotMode = DotMode.ANY_EXCEPT_NEWLINE


@dataclass
class WordBoundary(Node):
    negative: bool = False


@dataclass
class Anchor(Node):
    kind: AnchorType = AnchorType.CARET


@dataclass
class ResetStartMatch(Node):
    pass  # \K


@dataclass
class OneDataUnit(Node):
    pass  # \C


@dataclass
class ExtendedUnicodeChar(Node):
    pass  # \X


class LiteralKind(Enum):
    RAW = auto()  # plain character
    HEX = auto()  # \x.. forms
    OCTAL = auto()  # \0.. forms
    QUOTED = auto()  # \cX, \t etc., or \Q..\E block


@dataclass
class Literal(Node):
    value: str = ""
    kind: LiteralKind = LiteralKind.RAW


@dataclass
class ClassShorthandNode(Node):
    shorthand: ClassShorthand = ClassShorthand.DECIMAL_DIGIT
    property_name: Optional[str] = None  # for \p{..} and \P{..}


@dataclass
class CharacterClass(Node):
    negated: bool = False
    items: List["CCItem"] = field(default_factory=list)


# --- Character class items -----------------------------------------------------

@dataclass
class CharacterClassRange(Node):
    start: "Literal" = None  # type: ignore[assignment]
    end: "Literal" = None  # type: ignore[assignment]


@dataclass
class PosixCharacterClass(Node):
    name: str = ""
    negated: bool = False


CCItem = Union[Literal, CharacterClassRange, ClassShorthandNode, PosixCharacterClass]


@dataclass
class Group(Node):
    content: Alternation = None  # type: ignore[assignment]
    capturing: bool = True
    index: Optional[int] = None
    name: Optional[str] = None
    atomic: bool = False
    branch_reset: bool = False
    # Scoped flag overrides for this group's content (?:imx: ...)
    local_set_flags: Set[Flag] = field(default_factory=set)
    local_unset_flags: Set[Flag] = field(default_factory=set)


@dataclass
class LookAround(Node):
    kind: LookKind = LookKind.AHEAD_POSITIVE
    content: Alternation = None  # type: ignore[assignment]


@dataclass
class Backref(Node):
    index: int = 0


@dataclass
class NamedBackref(Node):
    name: str = ""


@dataclass
class SubroutineRef(Node):
    kind: SubroutineKind = SubroutineKind.RECURSE
    n: Optional[int] = None
    name: Optional[str] = None


@dataclass
class Conditional(Node):
    condition: "Condition" = None  # type: ignore[assignment]
    yes: Alternation = None  # type: ignore[assignment]
    no: Optional[Alternation] = None


@dataclass
class InlineOptions(Node):
    set_flags: Set[Flag] = field(default_factory=set)
    unset_flags: Set[Flag] = field(default_factory=set)


@dataclass
class Callout(Node):
    number: Optional[int] = None


@dataclass
class Comment(Node):
    text: str = ""


@dataclass
class BacktrackControl(Node):
    kind: BacktrackControlKind = BacktrackControlKind.ACCEPT
    name: Optional[str] = None


@dataclass
class UnresolvedNumericEscape(Node):
    digits: str = ""  # raw decimal sequence without leading backslash
    in_character_class: bool = False


# Conditions for conditional patterns


@dataclass
class CondGroupNum(Node):
    absolute: bool = True
    n: int = 0


@dataclass
class CondGroupName(Node):
    name: str = ""


@dataclass
class CondRecurse(Node):
    n: Optional[int] = None
    name: Optional[str] = None


@dataclass
class CondAssert(Node):
    assertion: LookAround = None  # type: ignore[assignment]


Condition = Union[CondGroupNum, CondGroupName, CondRecurse, CondAssert]


# Element union for sequence items
Element = Union[
    Literal,
    ClassShorthandNode,
    CharacterClass,
    Quantified,
    Dot,
    WordBoundary,
    Anchor,
    ResetStartMatch,
    OneDataUnit,
    ExtendedUnicodeChar,
    Group,
    LookAround,
    Backref,
    NamedBackref,
    SubroutineRef,
    Conditional,
    InlineOptions,
    Callout,
    BacktrackControl,
    UnresolvedNumericEscape,
]


