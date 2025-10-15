import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from yapp.ast.nodes import (
    Alternation,
    Anchor,
    AnchorType,
    Backref,
    BacktrackControl,
    BacktrackControlKind,
    Callout,
    CharacterClass,
    CharacterClassRange,
    ClassShorthand,
    ClassShorthandNode,
    Comment,
    Conditional,
    CondAssert,
    Dot,
    Element,
    Flag,
    Group,
    InlineOptions,
    Literal,
    LiteralKind,
    LookAround,
    LookKind,
    NamedBackref,
    Quantified,
    Quantifier,
    QuantifierMode,
    Regex,
    Sequence,
    SubroutineKind,
    SubroutineRef,
    WordBoundary,
    ResetStartMatch,
    OneDataUnit,
    ExtendedUnicodeChar,
    PosixCharacterClass,
)
from yapp.ast.serialize import regex_to_pattern


def _make_regex(sequence_elements: list[Element]) -> Regex:
    seq = Sequence(elements=sequence_elements)
    alt = Alternation(branches=[seq])
    return Regex(alternation=alt)


def test_regex_to_pattern_basic_literals_and_backref():
    elems = [
        Literal(value="a", kind=LiteralKind.RAW),
        Quantified(
            atom=Literal(value="b", kind=LiteralKind.RAW),
            quantifier=Quantifier(minimum=1, maximum=None, mode=QuantifierMode.GREEDY),
        ),
        Backref(index=1),
    ]
    regex = _make_regex(elems)
    # Simulate collapsed alternation (Regex.alternation may hold a Sequence)
    regex.alternation = regex.alternation.branches[0]  # type: ignore[assignment]
    assert regex_to_pattern(regex) == r"ab+\1"


def test_regex_to_pattern_named_group_and_character_class():
    char_class = CharacterClass(
        negated=False,
        items=[
            Literal(value="a", kind=LiteralKind.RAW),
            CharacterClassRange(
                start=Literal(value="b", kind=LiteralKind.RAW),
                end=Literal(value="c", kind=LiteralKind.RAW),
            ),
            ClassShorthandNode(shorthand=ClassShorthand.DECIMAL_DIGIT),
            PosixCharacterClass(name="alpha", negated=False),
        ],
    )
    group = Group(
        capturing=True,
        name="word",
        content=Alternation(branches=[Sequence(elements=[char_class])]),
    )
    quantified_group = Quantified(
        atom=group,
        quantifier=Quantifier(minimum=0, maximum=1, mode=QuantifierMode.LAZY),
    )
    elems = [
        Anchor(kind=AnchorType.CARET),
        quantified_group,
        Anchor(kind=AnchorType.END_OF_SUBJECT_OR_LINE),
    ]
    regex = _make_regex(elems)
    assert regex_to_pattern(regex) == r"^(?<word>[ab-c\d[:alpha:]])??$"


def test_regex_to_pattern_conditionals_and_controls():
    lookaround = LookAround(
        kind=LookKind.AHEAD_POSITIVE,
        content=Alternation(
            branches=[Sequence(elements=[Literal(value="a", kind=LiteralKind.RAW)])]
        ),
    )
    conditional = Conditional(
        condition=CondAssert(assertion=lookaround),
        yes=Alternation(branches=[Sequence(elements=[Literal(value="b", kind=LiteralKind.RAW)])]),
        no=Alternation(
            branches=[
                Sequence(
                    elements=[
                        BacktrackControl(kind=BacktrackControlKind.PRUNE, name="cut")
                    ]
                )
            ]
        ),
    )
    elems = [
        conditional,
        SubroutineRef(kind=SubroutineKind.RECURSE),
        SubroutineRef(kind=SubroutineKind.ABSOLUTE, n=2),
        SubroutineRef(kind=SubroutineKind.RELATIVE, n=3),
        SubroutineRef(kind=SubroutineKind.RELATIVE, n=-1),
        SubroutineRef(kind=SubroutineKind.NAMED, name="foo"),
        SubroutineRef(kind=SubroutineKind.PYTHON_NAMED, name="bar"),
        InlineOptions(set_flags={Flag.I, Flag.M}, unset_flags={Flag.S}),
        LookAround(
            kind=LookKind.BEHIND_NEGATIVE,
            content=Alternation(
                branches=[Sequence(elements=[Literal(value="z", kind=LiteralKind.RAW)])]
            ),
        ),
        Callout(),
        Callout(number=3),
        BacktrackControl(kind=BacktrackControlKind.THEN, name="to_end"),
        BacktrackControl(kind=BacktrackControlKind.ACCEPT),
        Comment(text="(?#note)"),
    ]
    regex = _make_regex(elems)
    expected = (
        r"(?(?=a)b|(*PRUNE:cut))"
        r"(?R)"
        r"(?2)"
        r"(?+3)"
        r"(?-1)"
        r"(?&foo)"
        r"(?P>bar)"
        r"(?im-s)"
        r"(?<!z)"
        r"(?C)"
        r"(?C3)"
        r"(*THEN:to_end)"
        r"(*ACCEPT)"
        r"(?#note)"
    )
    assert regex_to_pattern(regex) == expected


def test_regex_to_pattern_miscellaneous_nodes():
    quantified_dot = Quantified(
        atom=Dot(),
        quantifier=Quantifier(minimum=2, maximum=5, mode=QuantifierMode.POSSESSIVE),
    )
    negated_class = CharacterClass(
        negated=True,
        items=[
            Literal(value="-", kind=LiteralKind.RAW),
            CharacterClassRange(
                start=Literal(value="A", kind=LiteralKind.RAW),
                end=Literal(value="Z", kind=LiteralKind.RAW),
            ),
            ClassShorthandNode(shorthand=ClassShorthand.NOT_WHITE_SPACE),
        ],
    )
    elems = [
        Anchor(kind=AnchorType.START_OF_SUBJECT),
        WordBoundary(negative=True),
        Literal(value="x", kind=LiteralKind.RAW),
        Literal(value=r"\x{41}", kind=LiteralKind.HEX),
        Literal(value=r"\012", kind=LiteralKind.OCTAL),
        Literal(value=r"\t", kind=LiteralKind.QUOTED),
        ResetStartMatch(),
        OneDataUnit(),
        ExtendedUnicodeChar(),
        quantified_dot,
        ClassShorthandNode(shorthand=ClassShorthand.WORD_CHAR),
        negated_class,
        NamedBackref(name="word"),
    ]
    regex = _make_regex(elems)
    expected = (
        r"\A"
        r"\B"
        r"x"
        r"\x{41}"
        r"\012"
        r"\t"
        r"\K"
        r"\C"
        r"\X"
        r".{2,5}+"
        r"\w"
        r"[^-A-Z\S]"
        r"\k<word>"
    )
    assert regex_to_pattern(regex) == expected
