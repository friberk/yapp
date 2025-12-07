"""Semantic AST node definitions for PCRE patterns.

Each dataclass captures the semantic intent of a PCRE construct after the parser and
subsequent semantic passes resolve syntactic sugar.  Nodes carry optional
:class:`Span` data so downstream tooling can map semantics back to the original
pattern text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional, Union, Set, Tuple


# --- Spans --------------------------------------------------------------------


@dataclass(frozen=True)
class Span:
    """Byte offsets into the original pattern.

    :param start: Inclusive start index (0-based).
    :param end: Exclusive end index.
    """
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


# --- Start-of-pattern option enums -----------------------------------------


class NewlineConvention(Enum):
    """Newline convention for pattern matching."""
    CR = auto()            # (*CR)
    LF = auto()            # (*LF)
    CRLF = auto()          # (*CRLF)
    ANYCRLF = auto()       # (*ANYCRLF)
    ANY = auto()           # (*ANY)
    NUL = auto()           # (*NUL)
    BSR_ANYCRLF = auto()   # (*BSR_ANYCRLF)
    BSR_UNICODE = auto()   # (*BSR_UNICODE)


class UTFMode(Enum):
    """UTF encoding mode."""
    UTF = auto()           # (*UTF)
    UTF8 = auto()          # (*UTF8)
    UTF16 = auto()         # (*UTF16)
    UTF32 = auto()         # (*UTF32)
    UCP = auto()           # (*UCP)


class OptimizationControl(Enum):
    """Optimization control options."""
    NO_START_OPT = auto()      # (*NO_START_OPT)
    NO_AUTO_POSSESS = auto()   # (*NO_AUTO_POSSESS)


class LimitType(Enum):
    """Limit option types."""
    HEAP = auto()    # (*LIMIT_HEAP=n)
    MATCH = auto()   # (*LIMIT_MATCH=n)
    DEPTH = auto()   # (*LIMIT_DEPTH=n)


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
    """Base class for all semantic AST nodes."""
    span: Optional[Span] = None


@dataclass
class Regex(Node):
    """Root node representing an entire PCRE pattern."""
    start_options: List["StartOption"] = field(default_factory=list)
    alternation: "Alternation" = None  # type: ignore[assignment]


@dataclass
class Alternation(Node):
    """Top-level alternation made of one or more :class:`Sequence` branches."""
    branches: List["Sequence"] = field(default_factory=list)


@dataclass
class Sequence(Node):
    """Ordered list of semantic elements evaluated left-to-right."""
    elements: List["Element"] = field(default_factory=list)


# --- Start-of-pattern options -------------------------------------------------


@dataclass
class StartOption(Node):
    """Base class for start-of-pattern options."""
    pass


@dataclass
class NewlineOption(StartOption):
    """Newline convention option like (*CR), (*LF), (*BSR_UNICODE)."""
    convention: NewlineConvention = NewlineConvention.CR


@dataclass
class UTFOption(StartOption):
    """UTF/UCP mode option like (*UTF), (*UTF8), (*UCP)."""
    mode: UTFMode = UTFMode.UTF


@dataclass
class OptimizationOption(StartOption):
    """Optimization control like (*NO_START_OPT), (*NO_AUTO_POSSESS)."""
    control: OptimizationControl = OptimizationControl.NO_START_OPT


@dataclass
class LimitOption(StartOption):
    """Limit option like (*LIMIT_HEAP=n), (*LIMIT_MATCH=n), (*LIMIT_DEPTH=n)."""
    limit_type: LimitType = LimitType.HEAP
    value: int = 0


# --- Script runs (PCRE2) ------------------------------------------------------


@dataclass
class ScriptRun(Node):
    """Script run construct like (*sr:...) or (*asr:...)."""
    content: "Alternation" = None  # type: ignore[assignment]
    atomic: bool = False


# --- Elements -----------------------------------------------------------------


@dataclass
class Quantifier(Node):
    """Quantifier metadata for a quantifiable element."""
    minimum: int = 0
    maximum: Optional[int] = None  # None means unbounded
    mode: QuantifierMode = QuantifierMode.GREEDY


@dataclass
class Quantified(Node):
    """Wrapper binding a quantifiable atom with its :class:`Quantifier`."""
    atom: "Element" = None  # type: ignore[assignment]
    quantifier: Quantifier = None  # type: ignore[assignment]


@dataclass
class Dot(Node):
    """Represents the ``.`` meta-character with mode-dependent semantics."""
    mode: DotMode = DotMode.ANY_EXCEPT_NEWLINE


@dataclass
class WordBoundary(Node):
    """Word boundary assertion (``\\b`` or ``\\B``)."""
    negative: bool = False


@dataclass
class Anchor(Node):
    """Zero-width anchors such as ``^``, ``$``, or ``\\G``."""
    kind: AnchorType = AnchorType.CARET


@dataclass
class ResetStartMatch(Node):
    """Represents the ``\\K`` escape that resets the start-of-match position."""
    pass  # \K


@dataclass
class OneDataUnit(Node):
    """The ``\\C`` escape that consumes a single data unit."""
    pass  # \C


@dataclass
class ExtendedUnicodeChar(Node):
    """The ``\\X`` escape that matches an extended Unicode character."""
    pass  # \X


class LiteralKind(Enum):
    RAW = auto()  # plain character
    HEX = auto()  # \x.. forms
    OCTAL = auto()  # \0.. forms
    QUOTED = auto()  # \cX, \t etc., or \Q..\E block


@dataclass
class Literal(Node):
    """Literal character or escape sequence captured from the source text."""
    value: str = ""
    kind: LiteralKind = LiteralKind.RAW


@dataclass
class ClassShorthandNode(Node):
    """Represents class shorthands such as ``\\d`` or Unicode properties."""
    shorthand: ClassShorthand = ClassShorthand.DECIMAL_DIGIT
    property_name: Optional[str] = None  # for \p{..} and \P{..}


@dataclass
class CharacterClass(Node):
    """Semantic representation of a ``[...]`` character class."""
    negated: bool = False
    items: List["CCItem"] = field(default_factory=list)


# --- Character class items -----------------------------------------------------

@dataclass
class CharacterClassRange(Node):
    """Character class range with semantic :class:`Literal` endpoints."""
    start: "Literal" = None  # type: ignore[assignment]
    end: "Literal" = None  # type: ignore[assignment]


@dataclass
class PosixCharacterClass(Node):
    """POSIX character class token such as ``[:alpha:]`` or ``[:^word:]``."""
    name: str = ""
    negated: bool = False


CCItem = Union[Literal, CharacterClassRange, ClassShorthandNode, PosixCharacterClass]


@dataclass
class Group(Node):
    """Capturing or non-capturing group with optional local flag overrides."""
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
    """Lookaround assertion with an embedded alternation."""
    kind: LookKind = LookKind.AHEAD_POSITIVE
    content: Alternation = None  # type: ignore[assignment]


@dataclass
class Backref(Node):
    """Numeric back-reference to a previously opened capturing group."""
    index: int = 0


@dataclass
class NamedBackref(Node):
    """Named back-reference (``\\k<name>`` and variants)."""
    name: str = ""


@dataclass
class SubroutineRef(Node):
    """Subroutine call or recursive pattern invocation."""
    kind: SubroutineKind = SubroutineKind.RECURSE
    n: Optional[int] = None
    name: Optional[str] = None


@dataclass
class Conditional(Node):
    """Conditional pattern of the form ``(?(cond)yes|no)``."""
    condition: "Condition" = None  # type: ignore[assignment]
    yes: Alternation = None  # type: ignore[assignment]
    no: Optional[Alternation] = None


@dataclass
class InlineOptions(Node):
    """Inline flag scope modifiers such as ``(?im-s)``."""
    set_flags: Set[Flag] = field(default_factory=set)
    unset_flags: Set[Flag] = field(default_factory=set)


@dataclass
class Callout(Node):
    """PCRE callout (``(?C)``, ``(?Cnumber)``, or ``(?C'name')``)."""
    number: Optional[int] = None
    name: Optional[str] = None        # For named callouts (?C'name') or (?C"name")
    quote_style: Optional[str] = None  # "'" or '"' for named callouts


@dataclass
class Comment(Node):
    """Verbose-mode comment ``(?#...)``."""
    text: str = ""


@dataclass
class BacktrackControl(Node):
    """Backtracking control verbs like ``(*PRUNE)`` or ``(*THEN:name)``."""
    kind: BacktrackControlKind = BacktrackControlKind.ACCEPT
    name: Optional[str] = None


@dataclass
class UnresolvedNumericEscape(Node):
    """Placeholder for numeric escapes pending back-reference resolution."""
    digits: str = ""  # raw decimal sequence without leading backslash
    in_character_class: bool = False


# Conditions for conditional patterns


@dataclass
class CondGroupNum(Node):
    """Condition referencing a numbered capturing group."""
    absolute: bool = True
    n: int = 0


@dataclass
class CondGroupName(Node):
    """Condition referencing a named capturing group."""
    name: str = ""


@dataclass
class CondRecurse(Node):
    """Conditional predicate on recursion depth or named recursion."""
    n: Optional[int] = None
    name: Optional[str] = None


@dataclass
class CondAssert(Node):
    """Condition that embeds a lookaround assertion."""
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
    ScriptRun,
    UnresolvedNumericEscape,
]
