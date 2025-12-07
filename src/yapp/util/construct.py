"""Construct classification for PCRE patterns.

This module classifies regex constructs into categories that determine
how they should be inserted into an existing pattern.
"""

from __future__ import annotations

import re
from enum import Enum, auto
from typing import Optional


class ConstructCategory(Enum):
    """Categories of PCRE constructs for insertion logic."""

    START_OPTION = auto()       # (*CR), (*UTF), etc. - must go at pattern start
    ANCHOR = auto()             # ^, $, \A, \Z, \z, \b, \B - position assertions
    QUANTIFIER = auto()         # *, +, ?, {n,m} - attach to preceding atom
    ATOM = auto()               # \d, \w, ., [a-z] - standalone elements
    MODIFIER = auto()           # (?i), (?m) - inline options
    GROUP_WRAPPER = auto()      # (, (?:, (?>, (?<name> - wraps content
    LOOKAROUND = auto()         # (?=, (?!, (?<=, (?<! - assertions with content
    BACKREF = auto()            # \1, \k<name> - needs renumbering
    BACKTRACK_CONTROL = auto()  # (*ACCEPT), (*FAIL), etc.
    CC_WRAPPER = auto()         # [, [^ - character class wrappers
    SCRIPT_RUN = auto()         # (*sr:, (*asr: - script run wrappers
    CONDITIONAL = auto()        # (?(cond) - conditional patterns
    INVALID = auto()            # unrecognized


# Pattern definitions for classification
_START_OPTIONS = frozenset([
    "(*CR)", "(*LF)", "(*CRLF)", "(*ANYCRLF)", "(*ANY)", "(*NUL)",
    "(*BSR_ANYCRLF)", "(*BSR_UNICODE)",
    "(*UTF)", "(*UTF8)", "(*UTF16)", "(*UTF32)", "(*UCP)",
    "(*NO_START_OPT)", "(*NO_AUTO_POSSESS)",
])

_START_OPTION_PATTERNS = [
    re.compile(r"^\(\*LIMIT_HEAP=\d+\)$"),
    re.compile(r"^\(\*LIMIT_MATCH=\d+\)$"),
    re.compile(r"^\(\*LIMIT_DEPTH=\d+\)$"),
]

_ANCHORS = frozenset([
    "^", "$",
    r"\A", r"\Z", r"\z", r"\G",
    r"\b", r"\B",
])

_SIMPLE_QUANTIFIERS = frozenset([
    "*", "+", "?",
    "*?", "+?", "??",
    "*+", "++", "?+",
])

_QUANTIFIER_PATTERN = re.compile(
    r"^(\*|\+|\?|\{\d+\}|\{\d+,\}|\{\d+,\d+\})(\?|\+)?$"
)

_ATOM_SHORTHANDS = frozenset([
    r"\d", r"\D", r"\w", r"\W", r"\s", r"\S",
    r"\h", r"\H", r"\v", r"\V",
    r"\R", r"\N", r"\X",
    r"\C", r"\K",
    ".",
])

_BACKTRACK_CONTROLS = frozenset([
    "(*ACCEPT)", "(*FAIL)", "(*F)",
    "(*COMMIT)",
])

_BACKTRACK_WITH_NAME = [
    re.compile(r"^\(\*MARK(:[^)]+)?\)$"),
    re.compile(r"^\(\*PRUNE(:[^)]+)?\)$"),
    re.compile(r"^\(\*SKIP(:[^)]+)?\)$"),
    re.compile(r"^\(\*THEN(:[^)]+)?\)$"),
]

# Patterns for group wrappers (incomplete constructs that wrap content)
_GROUP_WRAPPER_PATTERNS = [
    re.compile(r"^\($"),                    # capturing group
    re.compile(r"^\(\?:$"),                 # non-capturing group
    re.compile(r"^\(\?>$"),                 # atomic group
    re.compile(r"^\(\?\|$"),                # branch reset group
    re.compile(r"^\(\?<[a-zA-Z_][a-zA-Z0-9_]*>$"),  # named group
    re.compile(r"^\(\?'[a-zA-Z_][a-zA-Z0-9_]*'$"),  # named group alt syntax
    re.compile(r"^\(\?P<[a-zA-Z_][a-zA-Z0-9_]*>$"),  # Python named group
]

_LOOKAROUND_PATTERNS = [
    re.compile(r"^\(\?=$"),                 # positive lookahead
    re.compile(r"^\(\?!$"),                 # negative lookahead
    re.compile(r"^\(\?<=$"),                # positive lookbehind
    re.compile(r"^\(\?<!$"),                # negative lookbehind
]

_SCRIPT_RUN_PATTERNS = [
    re.compile(r"^\(\*sr:$"),               # script run
    re.compile(r"^\(\*script_run:$"),       # script run full
    re.compile(r"^\(\*asr:$"),              # atomic script run
    re.compile(r"^\(\*atomic_script_run:$"),  # atomic script run full
]

# Matches (?i), (?im-s), (?-i), etc. but requires at least one flag
_MODIFIER_PATTERN = re.compile(r"^\(\?([iJmsSuUxX]+(-[iJmsSuUxX]+)?|-[iJmsSuUxX]+)\)$")

_BACKREF_PATTERNS = [
    re.compile(r"^\\[1-9]$"),               # \1 - \9
    re.compile(r"^\\g\{-?\d+\}$"),          # \g{1}, \g{-1}
    re.compile(r"^\\g<-?\d+>$"),            # \g<1>, \g<-1>
    re.compile(r"^\\g'-?\d+'$"),            # \g'1', \g'-1'
    re.compile(r"^\\k<[a-zA-Z_][a-zA-Z0-9_]*>$"),  # \k<name>
    re.compile(r"^\\k'[a-zA-Z_][a-zA-Z0-9_]*'$"),  # \k'name'
    re.compile(r"^\\k\{[a-zA-Z_][a-zA-Z0-9_]*\}$"),  # \k{name}
]

_UNICODE_PROPERTY_PATTERN = re.compile(r"^\\[pP]\{[^}]+\}$")

_HEX_ESCAPE_PATTERNS = [
    re.compile(r"^\\x[0-9a-fA-F]{2}$"),     # \xNN
    re.compile(r"^\\x\{[0-9a-fA-F]+\}$"),   # \x{NNNN}
]

_OCTAL_ESCAPE_PATTERN = re.compile(r"^\\o\{[0-7]+\}$")

_CONTROL_CHAR_PATTERN = re.compile(r"^\\c[A-Za-z]$")

_POSIX_CLASS_PATTERN = re.compile(r"^\[:(\^)?[a-z]+:\]$")


def classify_construct(construct: str) -> ConstructCategory:
    """Classify a regex construct for insertion purposes.

    :param construct: The regex construct string (e.g., "*", "(?=", "\\d")
    :returns: The category of the construct
    """
    if not construct:
        return ConstructCategory.INVALID

    # Start options - must go at pattern start
    if construct in _START_OPTIONS:
        return ConstructCategory.START_OPTION
    for pattern in _START_OPTION_PATTERNS:
        if pattern.match(construct):
            return ConstructCategory.START_OPTION

    # Anchors - zero-width position assertions
    if construct in _ANCHORS:
        return ConstructCategory.ANCHOR

    # Quantifiers - attach to preceding atom
    if construct in _SIMPLE_QUANTIFIERS:
        return ConstructCategory.QUANTIFIER
    if _QUANTIFIER_PATTERN.match(construct):
        return ConstructCategory.QUANTIFIER

    # Backtrack control verbs
    if construct in _BACKTRACK_CONTROLS:
        return ConstructCategory.BACKTRACK_CONTROL
    for pattern in _BACKTRACK_WITH_NAME:
        if pattern.match(construct):
            return ConstructCategory.BACKTRACK_CONTROL

    # Script run wrappers
    for pattern in _SCRIPT_RUN_PATTERNS:
        if pattern.match(construct):
            return ConstructCategory.SCRIPT_RUN

    # Group wrappers
    for pattern in _GROUP_WRAPPER_PATTERNS:
        if pattern.match(construct):
            return ConstructCategory.GROUP_WRAPPER

    # Lookaround wrappers
    for pattern in _LOOKAROUND_PATTERNS:
        if pattern.match(construct):
            return ConstructCategory.LOOKAROUND

    # Inline modifiers
    if _MODIFIER_PATTERN.match(construct):
        return ConstructCategory.MODIFIER

    # Backreferences
    for pattern in _BACKREF_PATTERNS:
        if pattern.match(construct):
            return ConstructCategory.BACKREF

    # Character class wrappers
    if construct == "[" or construct == "[^":
        return ConstructCategory.CC_WRAPPER

    # Conditional start
    if construct.startswith("(?("):
        return ConstructCategory.CONDITIONAL

    # Atoms - shorthands and escapes
    if construct in _ATOM_SHORTHANDS:
        return ConstructCategory.ATOM

    # Unicode property escapes
    if _UNICODE_PROPERTY_PATTERN.match(construct):
        return ConstructCategory.ATOM

    # Hex escapes
    for pattern in _HEX_ESCAPE_PATTERNS:
        if pattern.match(construct):
            return ConstructCategory.ATOM

    # Octal brace escape
    if _OCTAL_ESCAPE_PATTERN.match(construct):
        return ConstructCategory.ATOM

    # Control char escapes
    if _CONTROL_CHAR_PATTERN.match(construct):
        return ConstructCategory.ATOM

    # POSIX character classes (inside [...])
    if _POSIX_CLASS_PATTERN.match(construct):
        return ConstructCategory.ATOM

    # Single literal character
    if len(construct) == 1 and construct not in "[](){}|^$.*+?\\":
        return ConstructCategory.ATOM

    # Escaped literal
    if len(construct) == 2 and construct[0] == "\\" and construct[1] in "[](){}|^$.*+?\\-/":
        return ConstructCategory.ATOM

    return ConstructCategory.INVALID


def get_construct_info(construct: str) -> dict:
    """Get detailed information about a construct.

    :param construct: The regex construct string
    :returns: Dictionary with category and additional metadata
    """
    category = classify_construct(construct)

    info = {
        "construct": construct,
        "category": category,
        "category_name": category.name,
    }

    if category == ConstructCategory.QUANTIFIER:
        # Parse quantifier details
        info["is_lazy"] = construct.endswith("?") and not construct == "?"
        info["is_possessive"] = construct.endswith("+") and not construct == "+"

    if category == ConstructCategory.GROUP_WRAPPER:
        # Determine group type
        if construct == "(":
            info["group_type"] = "capturing"
        elif construct == "(?:":
            info["group_type"] = "non_capturing"
        elif construct == "(?>":
            info["group_type"] = "atomic"
        elif construct == "(?|":
            info["group_type"] = "branch_reset"
        else:
            info["group_type"] = "named"

    if category == ConstructCategory.LOOKAROUND:
        if construct == "(?=":
            info["look_type"] = "ahead_positive"
        elif construct == "(?!":
            info["look_type"] = "ahead_negative"
        elif construct == "(?<=":
            info["look_type"] = "behind_positive"
        elif construct == "(?<!":
            info["look_type"] = "behind_negative"

    return info


__all__ = ["ConstructCategory", "classify_construct", "get_construct_info"]
