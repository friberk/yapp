"""Utilities for serialising the semantic PCRE AST.

The helpers in this module offer two complementary conversions:

* :func:`regex_to_pattern` reconstructs a canonical PCRE string from a
  :class:`~yapp.ast.nodes.Regex` tree.
* :func:`to_serializable` converts dataclasses and enums into JSON-friendly
  payloads suited for logging or API responses.
"""

from __future__ import annotations

from dataclasses import is_dataclass, fields
from enum import Enum
from typing import Any, Iterable, Union

from .nodes import (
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
    CondGroupName,
    CondGroupNum,
    CondRecurse,
    Dot,
    Element,
    ExtendedUnicodeChar,
    Flag,
    Group,
    InlineOptions,
    LimitOption,
    LimitType,
    Literal,
    LiteralKind,
    LookAround,
    LookKind,
    NamedBackref,
    NewlineConvention,
    NewlineOption,
    OneDataUnit,
    OptimizationControl,
    OptimizationOption,
    PosixCharacterClass,
    Quantified,
    Quantifier,
    QuantifierMode,
    Regex,
    ResetStartMatch,
    ScriptRun,
    Sequence,
    StartOption,
    SubroutineKind,
    SubroutineRef,
    UnresolvedNumericEscape,
    UTFMode,
    UTFOption,
    WordBoundary,
)

Branch = Union[Alternation, Sequence]

FLAG_CHAR_MAP = {
    Flag.I: "i",
    Flag.J: "J",
    Flag.M: "m",
    Flag.S: "s",
    Flag.U: "U",
    Flag.X: "x",
}

BACKTRACK_TEMPLATES = {
    BacktrackControlKind.ACCEPT: "(*ACCEPT)",
    BacktrackControlKind.FAIL: "(*FAIL)",
    BacktrackControlKind.COMMIT: "(*COMMIT)",
}

LOOK_PREFIX = {
    LookKind.AHEAD_POSITIVE: "(?=",
    LookKind.AHEAD_NEGATIVE: "(?!",
    LookKind.BEHIND_POSITIVE: "(?<=",
    LookKind.BEHIND_NEGATIVE: "(?<!",
}


def regex_to_pattern(regex: Regex) -> str:
    """Render a semantic AST back into a PCRE pattern.

    The serializer emits a canonical string representation that mirrors the
    semantics captured by the AST. It is designed for round-tripping or
    re-emitting patterns after analysis.

    :param regex: Root :class:`~yapp.ast.nodes.Regex` node to serialise.
    :returns: Canonical PCRE pattern text.
    """
    prefix = "".join(_render_start_option(opt) for opt in regex.start_options)
    return prefix + _render_branch(regex.alternation)


def _render_start_option(opt: StartOption) -> str:
    if isinstance(opt, NewlineOption):
        mapping = {
            NewlineConvention.CR: "(*CR)",
            NewlineConvention.LF: "(*LF)",
            NewlineConvention.CRLF: "(*CRLF)",
            NewlineConvention.ANYCRLF: "(*ANYCRLF)",
            NewlineConvention.ANY: "(*ANY)",
            NewlineConvention.NUL: "(*NUL)",
            NewlineConvention.BSR_ANYCRLF: "(*BSR_ANYCRLF)",
            NewlineConvention.BSR_UNICODE: "(*BSR_UNICODE)",
        }
        return mapping.get(opt.convention, "(*CR)")
    if isinstance(opt, UTFOption):
        mapping = {
            UTFMode.UTF: "(*UTF)",
            UTFMode.UTF8: "(*UTF8)",
            UTFMode.UTF16: "(*UTF16)",
            UTFMode.UTF32: "(*UTF32)",
            UTFMode.UCP: "(*UCP)",
        }
        return mapping.get(opt.mode, "(*UTF)")
    if isinstance(opt, OptimizationOption):
        mapping = {
            OptimizationControl.NO_START_OPT: "(*NO_START_OPT)",
            OptimizationControl.NO_AUTO_POSSESS: "(*NO_AUTO_POSSESS)",
        }
        return mapping.get(opt.control, "(*NO_START_OPT)")
    if isinstance(opt, LimitOption):
        mapping = {
            LimitType.HEAP: "HEAP",
            LimitType.MATCH: "MATCH",
            LimitType.DEPTH: "DEPTH",
        }
        limit_name = mapping.get(opt.limit_type, "HEAP")
        return f"(*LIMIT_{limit_name}={opt.value})"
    raise TypeError(f"Unsupported start option: {type(opt)!r}")


def _render_branch(node: Branch) -> str:
    if isinstance(node, Alternation):
        return "|".join(_render_sequence(seq) for seq in node.branches)
    if isinstance(node, Sequence):
        return _render_sequence(node)
    raise TypeError(f"Unsupported branch node: {type(node)!r}")


def _render_sequence(seq: Sequence) -> str:
    return "".join(_render_element(el) for el in seq.elements)


def _render_element(el: Element) -> str:
    if isinstance(el, Literal):
        return _render_literal(el)
    if isinstance(el, ClassShorthandNode):
        return _render_shorthand(el)
    if isinstance(el, CharacterClass):
        return _render_character_class(el)
    if isinstance(el, Quantified):
        return _render_quantified(el)
    if isinstance(el, Dot):
        return "."
    if isinstance(el, WordBoundary):
        return "\\B" if el.negative else "\\b"
    if isinstance(el, Anchor):
        return _render_anchor(el)
    if isinstance(el, ResetStartMatch):
        return "\\K"
    if isinstance(el, OneDataUnit):
        return "\\C"
    if isinstance(el, ExtendedUnicodeChar):
        return "\\X"
    if isinstance(el, Group):
        return _render_group(el)
    if isinstance(el, LookAround):
        return _render_lookaround(el)
    if isinstance(el, Backref):
        return _render_backref(el.index)
    if isinstance(el, NamedBackref):
        return f"\\k<{el.name}>"
    if isinstance(el, SubroutineRef):
        return _render_subroutine(el)
    if isinstance(el, Conditional):
        return _render_conditional(el)
    if isinstance(el, InlineOptions):
        return _render_inline_options(el)
    if isinstance(el, Callout):
        return _render_callout(el)
    if isinstance(el, Comment):
        return el.text
    if isinstance(el, BacktrackControl):
        return _render_backtrack_control(el)
    if isinstance(el, ScriptRun):
        return _render_script_run(el)
    if isinstance(el, UnresolvedNumericEscape):
        # Fallback: treat as octal escape to avoid data loss.
        return f"\\{el.digits}"
    raise TypeError(f"Unsupported element: {type(el)!r}")


def _render_literal(lit: Literal) -> str:
    return lit.value


def _render_shorthand(node: ClassShorthandNode) -> str:
    if node.shorthand in (ClassShorthand.PROPERTY, ClassShorthand.NOT_PROPERTY):
        brace = "P" if node.shorthand is ClassShorthand.NOT_PROPERTY else "p"
        name = node.property_name or ""
        return f"\\{brace}{{{name}}}"
    return node.shorthand.value


def _render_character_class(cc: CharacterClass) -> str:
    inner = "".join(_render_cc_item(item) for item in cc.items)
    prefix = "[^" if cc.negated else "["
    return f"{prefix}{inner}]"


def _render_cc_item(item) -> str:
    if isinstance(item, Literal):
        return _render_literal(item)
    if isinstance(item, ClassShorthandNode):
        return _render_shorthand(item)
    if isinstance(item, CharacterClassRange):
        return f"{_render_literal(item.start)}-{_render_literal(item.end)}"
    if isinstance(item, PosixCharacterClass):
        neg = "^" if item.negated else ""
        return f"[:{neg}{item.name}:]"
    raise TypeError(f"Unsupported character class item: {type(item)!r}")


def _render_quantified(node: Quantified) -> str:
    atom = _render_element(node.atom)
    quant = _render_quantifier(node.quantifier)
    return f"{atom}{quant}"


def _render_quantifier(q: Quantifier) -> str:
    base = _render_quantifier_base(q)
    suffix = _render_quantifier_mode(q.mode)
    return f"{base}{suffix}"


def _render_quantifier_base(q: Quantifier) -> str:
    if q.minimum == 0 and q.maximum == 1:
        return "?"
    if q.minimum == 0 and q.maximum is None:
        return "*"
    if q.minimum == 1 and q.maximum is None:
        return "+"
    if q.maximum is None:
        return f"{{{q.minimum},}}"
    if q.minimum == q.maximum:
        return f"{{{q.minimum}}}"
    return f"{{{q.minimum},{q.maximum}}}"


def _render_quantifier_mode(mode: QuantifierMode) -> str:
    if mode is QuantifierMode.LAZY:
        return "?"
    if mode is QuantifierMode.POSSESSIVE:
        return "+"
    return ""


def _render_anchor(anchor: Anchor) -> str:
    mapping = {
        AnchorType.CARET: "^",
        AnchorType.DOLLAR: "$",
        AnchorType.START_OF_SUBJECT: "\\A",
        AnchorType.END_OF_SUBJECT_OR_LINE: "$",
        AnchorType.END_OF_SUBJECT_Z: "\\Z",
        AnchorType.ABSOLUTE_END_OF_SUBJECT: "\\z",
        AnchorType.PREVIOUS_MATCH: "\\G",
    }
    return mapping[anchor.kind]


def _render_group(group: Group) -> str:
    content = _render_branch(group.content) if group.content is not None else ""

    if group.capturing:
        if group.name:
            return f"(?<{group.name}>{content})"
        return f"({content})"

    if group.branch_reset:
        return f"(?|{content})"

    if group.atomic:
        return f"(?>{content})"

    flags = _render_flag_fragment(group.local_set_flags, group.local_unset_flags)
    if flags:
        return f"(?{flags}:{content})"
    return f"(?:{content})"


def _render_lookaround(look: LookAround) -> str:
    prefix = LOOK_PREFIX[look.kind]
    body = _render_branch(look.content) if look.content is not None else ""
    return f"{prefix}{body})"


def _render_backref(index: int) -> str:
    if 0 <= index <= 9:
        return f"\\{index}"
    return f"\\g{{{index}}}"


def _render_subroutine(ref: SubroutineRef) -> str:
    if ref.kind is SubroutineKind.RECURSE:
        return "(?R)"
    if ref.kind is SubroutineKind.ABSOLUTE and ref.n is not None:
        return f"(?{ref.n})"
    if ref.kind is SubroutineKind.RELATIVE and ref.n is not None:
        sign = "+" if ref.n >= 0 else ""
        return f"(?{sign}{ref.n})"
    if ref.kind is SubroutineKind.NAMED and ref.name is not None:
        return f"(?&{ref.name})"
    if ref.kind is SubroutineKind.PYTHON_NAMED and ref.name is not None:
        return f"(?P>{ref.name})"
    return "(?R)"


def _render_inline_options(node: InlineOptions) -> str:
    frag = _render_flag_fragment(node.set_flags, node.unset_flags)
    if not frag:
        raise ValueError("InlineOptions node requires at least one flag for serialization")
    return f"(?{frag})"


def _render_flag_fragment(set_flags: Iterable[Flag], unset_flags: Iterable[Flag]) -> str:
    set_part = "".join(_flags_sorted_chars(set_flags))
    unset_part = "".join(_flags_sorted_chars(unset_flags))
    if set_part and unset_part:
        return f"{set_part}-{unset_part}"
    if unset_part and not set_part:
        return f"-{unset_part}"
    return set_part


def _flags_sorted_chars(flags: Iterable[Flag]) -> Iterable[str]:
    ordered = sorted(flags, key=lambda f: FLAG_CHAR_MAP[f])
    for flag in ordered:
        yield FLAG_CHAR_MAP[flag]


def _render_conditional(cond: Conditional) -> str:
    condition = _render_condition(cond.condition)
    yes = _render_branch(cond.yes) if cond.yes is not None else ""
    if cond.no is None:
        return f"(?({condition}){yes})"
    no = _render_branch(cond.no)
    return f"(?({condition}){yes}|{no})"


def _render_condition(condition) -> str:
    if isinstance(condition, CondGroupNum):
        if condition.absolute:
            return str(condition.n)
        if condition.n >= 0:
            return f"+{condition.n}"
        return str(condition.n)
    if isinstance(condition, CondGroupName):
        return condition.name
    if isinstance(condition, CondRecurse):
        if condition.name is not None:
            return f"R&{condition.name}"
        if condition.n is not None:
            return f"R{condition.n}"
        return "R"
    if isinstance(condition, CondAssert):
        text = _render_lookaround(condition.assertion)
        return text[1:-1] if text.startswith("(") and text.endswith(")") else text
    raise TypeError(f"Unsupported conditional condition: {type(condition)!r}")


def _render_callout(callout: Callout) -> str:
    if callout.name is not None:
        quote = callout.quote_style or "'"
        return f"(?C{quote}{callout.name}{quote})"
    if callout.number is not None:
        return f"(?C{callout.number})"
    return "(?C)"


def _render_script_run(run: ScriptRun) -> str:
    content = _render_branch(run.content) if run.content is not None else ""
    if run.atomic:
        return f"(*asr:{content})"
    return f"(*sr:{content})"


def _render_backtrack_control(node: BacktrackControl) -> str:
    if node.kind in BACKTRACK_TEMPLATES:
        return BACKTRACK_TEMPLATES[node.kind]
    if node.kind is BacktrackControlKind.MARK:
        if node.name:
            return f"(*MARK:{node.name})"
        return "(*MARK)"
    if node.kind is BacktrackControlKind.PRUNE:
        return _render_optional_label("PRUNE", node.name)
    if node.kind is BacktrackControlKind.SKIP:
        return _render_optional_label("SKIP", node.name)
    if node.kind is BacktrackControlKind.THEN:
        return _render_optional_label("THEN", node.name)
    raise TypeError(f"Unsupported backtrack control: {node.kind!r}")


def _render_optional_label(kind: str, name: str | None) -> str:
    if name:
        return f"(*{kind}:{name})"
    return f"(*{kind})"


def to_serializable(value: Any) -> Any:
    """Convert AST objects into JSON-friendly structures.

    Dataclasses become dictionaries with an added ``\"__type__\"`` key,
    :class:`enum.Enum` instances are converted to their names, and collection
    types are traversed recursively. The output is suitable for serialisation
    with :mod:`json`.

    :param value: Object to serialise (AST node, enum, or collection).
    :returns: JSON-compatible representation.
    """
    if is_dataclass(value):
        data = {f.name: to_serializable(getattr(value, f.name)) for f in fields(value)}
        data["__type__"] = value.__class__.__name__
        return data
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, list):
        return [to_serializable(v) for v in value]
    if isinstance(value, set):
        return sorted(to_serializable(v) for v in value)
    if isinstance(value, dict):
        return {k: to_serializable(v) for k, v in value.items()}
    return value


__all__ = ["regex_to_pattern", "to_serializable"]
