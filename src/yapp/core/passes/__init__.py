"""Semantic passes that transform and validate the PCRE AST."""

from __future__ import annotations

from dataclasses import replace
import re
from typing import List, Optional, Tuple, Union

from ...ast.nodes import (
    Alternation,
    Anchor,
    AnchorType,
    Backref,
    Callout,
    CharacterClassRange,
    CCItem,
    CharacterClass,
    Comment,
    PosixCharacterClass,
    ClassShorthandNode,
    Conditional,
    Dot,
    Element,
    ExtendedUnicodeChar,
    Flag,
    Group,
    InlineOptions,
    Literal,
    LiteralKind,
    LookAround,
    NamedBackref,
    OneDataUnit,
    Quantified,
    Quantifier,
    Regex,
    ResetStartMatch,
    SubroutineRef,
    UnresolvedNumericEscape,
    WordBoundary,
    Span,
)
from ...errors import (
    DuplicateGroupName,
    InvalidCharacterClass,
    PCRESemanticError,
    UnknownGroupName,
    UnknownGroupNumber,
    VariableLengthLookbehind,
)
from ...errors import PCREError
from ..context import SemanticsContext, ScopeFlags


# --- Numbering pass ------------------------------------------------------------


def number_captures(ast: Regex, ctx: SemanticsContext) -> None:
    """Assign capture group indices and validate duplicate names.

    :param ast: Root AST to mutate in place.
    :param ctx: Semantic context tracking capture metadata and branch-reset
        state.
    :raises DuplicateGroupName: If a named capture is defined more than once
        without the ``J`` flag being active.
    """
    # Track seen names to detect duplicates (unless J flag is set)
    seen_names: dict[str, Span] = {}
    j_flag_active = False  # Track if J flag has been encountered

    def walk_element(el: Element):
        nonlocal j_flag_active

        if isinstance(el, InlineOptions):
            # Check if J flag is being set
            from ...ast.nodes import Flag
            if Flag.J in el.set_flags:
                j_flag_active = True
            return

        if isinstance(el, Group):
            if el.capturing:
                # Check for duplicate name if J flag is not set
                if el.name is not None:
                    if not j_flag_active and el.name in seen_names:
                        # Duplicate name found
                        first_occurrence = seen_names[el.name]
                        raise DuplicateGroupName(
                            f"A subpattern name must be unique. Group '{el.name}' was already defined at position {first_occurrence.start}",
                            el.span.start if el.span else None,
                            el.span.end if el.span else None
                        )

                    # Record this name's first occurrence (even with J flag, track for error messages)
                    if el.name not in seen_names:
                        seen_names[el.name] = el.span if el.span else Span(0, 0)

                # Assign a placeholder index; actual start/end should be already in span
                idx = ctx.add_group(el.span.start if el.span else 0, el.span.end if el.span else 0, el.name)
                el.index = idx
            if el.branch_reset:
                ctx.enter_branch_reset()
                for i, branch in enumerate(el.content.branches):
                    ctx.start_branch()
                    for inner in branch.elements:
                        walk_element(inner)
                ctx.exit_branch_reset()
            else:
                for branch in el.content.branches:
                    for inner in branch.elements:
                        walk_element(inner)
            return
        if isinstance(el, LookAround):
            for branch in el.content.branches:
                for inner in branch.elements:
                    walk_element(inner)
            return
        if isinstance(el, Conditional):
            for branch in el.yes.branches:
                for inner in branch.elements:
                    walk_element(inner)
            if el.no is not None:
                for branch in el.no.branches:
                    for inner in branch.elements:
                        walk_element(inner)
            return
        if isinstance(el, Quantified):
            walk_element(el.atom)

    for branch in ast.alternation.branches:
        for el in branch.elements:
            walk_element(el)


# --- Reference resolution pass -------------------------------------------------


def resolve_references(ast: Regex, ctx: SemanticsContext) -> None:
    """Resolve back-references, subroutine calls, and numeric escapes.

    :param ast: Root AST to mutate.
    :param ctx: Semantic context containing capture metadata.
    :raises UnknownGroupNumber: When a numeric back-reference targets an
        undefined group.
    :raises UnknownGroupName: When a named reference is unresolved.
    """
    def resolve_numeric_escape_seen(node: UnresolvedNumericEscape, seen: set[int]) -> List[Element]:
        if node.in_character_class:
            return [Literal(value="\\" + node.digits, kind=LiteralKind.OCTAL, span=node.span)]
        try:
            index = int(node.digits)
        except ValueError:
            return [Literal(value="\\" + node.digits, kind=LiteralKind.OCTAL, span=node.span)]
        s = node.digits
        # Single-digit rule: always a backref (or error)
        if len(s) == 1 and 1 <= index <= 9:
            if index in seen:
                return [Backref(index=index, span=node.span)]
            raise UnknownGroupNumber(f"Invalid backreference \\{index}", node.span.start if node.span else None, node.span.end if node.span else None)

        # Multi-digit: prefer the longest prefix matching an existing group number
        # e.g., if seen contains 11 and s is '11345', treat as backref 11 + literals '345'
        best_k = 0
        best_num = None
        for k in range(2, len(s) + 1):
            try:
                num = int(s[:k])
            except ValueError:
                break
            if num in seen:
                best_k = k
                best_num = num
        if best_k > 0 and best_num is not None:
            base = node.span.start if node.span else 0
            br_end = base + 1 + best_k  # backslash + best_k digits
            elems: List[Element] = [Backref(index=best_num, span=Span(base, br_end) if node.span else None)]
            # Remaining digits should appear as separate literals with correct spans
            for i, ch in enumerate(s[best_k:]):
                ch_start = br_end + i
                ch_end = ch_start + 1
                elems.append(Literal(value=ch, kind=LiteralKind.RAW, span=Span(ch_start, ch_end) if node.span else None))
            return elems

        # Otherwise treat as octal: up to 3 octal digits from the start
        if s[0] in '89':
            # invalid: not a backref and cannot be octal
            raise UnknownGroupNumber(f"Invalid backreference \\{s[0]}", node.span.start if node.span else None, node.span.end if node.span else None)
        oct_digits = []
        for ch in s:
            if len(oct_digits) == 3:
                break
            if ch in '01234567':
                oct_digits.append(ch)
            else:
                break
        prefix = ''.join(oct_digits)
        base = node.span.start if node.span else 0
        oct_end = base + 1 + len(prefix)
        elems = [Literal(value="\\" + prefix, kind=LiteralKind.OCTAL, span=Span(base, oct_end) if node.span else None)]
        for i, ch in enumerate(s[len(prefix):]):
            ch_start = oct_end + i
            ch_end = ch_start + 1
            elems.append(Literal(value=ch, kind=LiteralKind.RAW, span=Span(ch_start, ch_end) if node.span else None))
        return elems

    def walk_sequence(elements: List[Element], seen: set[int], named: dict[str, int]) -> List[Element]:
        out: List[Element] = []
        for el in elements:
            if isinstance(el, Group):
                # Add this capturing group index to seen immediately
                if el.capturing and el.index is not None:
                    seen.add(el.index)
                    if el.name:
                        named[el.name] = el.index
                # Recurse into group content with same seen/named (nested groups are visible)
                # Groups defined inside are added to the parent scope
                for branch in el.content.branches:
                    branch.elements = walk_sequence(branch.elements, seen, named)
                out.append(el)
            elif isinstance(el, LookAround):
                for branch in el.content.branches:
                    branch.elements = walk_sequence(branch.elements, set(seen), dict(named))
                out.append(el)
            elif isinstance(el, Conditional):
                el.yes.branches = [replace(seq, elements=walk_sequence(seq.elements, set(seen), dict(named))) for seq in el.yes.branches]
                if el.no is not None:
                    el.no.branches = [replace(seq, elements=walk_sequence(seq.elements, set(seen), dict(named))) for seq in el.no.branches]
                out.append(el)
            elif isinstance(el, Quantified):
                el.atom = walk_sequence([el.atom], seen, named)[0]
                out.append(el)
            elif isinstance(el, UnresolvedNumericEscape):
                out.extend(resolve_numeric_escape_seen(el, seen))
            elif isinstance(el, Backref):
                # Validate explicit backreferences from \g forms
                if el.index < 0:
                    # Relative backref: \g{-1} means "previous group"
                    # Convert to absolute index
                    max_seen = max(seen) if seen else 0
                    absolute_index = max_seen + el.index + 1
                    if absolute_index < 1 or absolute_index not in seen:
                        raise UnknownGroupNumber(
                            f"Invalid relative backreference \\g{{-{-el.index}}} (resolves to group {absolute_index})",
                            el.span.start if el.span else None,
                            el.span.end if el.span else None
                        )
                    # Update the node with absolute index for later processing
                    el = replace(el, index=absolute_index)
                elif el.index > 0:
                    # Absolute backref: \g1 or \g{1}
                    if el.index not in seen:
                        raise UnknownGroupNumber(
                            f"Invalid backreference \\g{el.index} (group not yet defined)",
                            el.span.start if el.span else None,
                            el.span.end if el.span else None
                        )
                out.append(el)
            elif isinstance(el, NamedBackref):
                # Validate named backreferences
                if el.name not in named:
                    raise UnknownGroupName(
                        f"Invalid named backreference to '{el.name}' (group not yet defined)",
                        el.span.start if el.span else None,
                        el.span.end if el.span else None
                    )
                out.append(el)
            else:
                out.append(el)
        return out

    for seq in ast.alternation.branches:
        seq.elements = walk_sequence(seq.elements, set(), {})


# --- Conditional validation ----------------------------------------------------


def validate_conditionals(ast: Regex, ctx: SemanticsContext) -> None:
    """Ensure conditional expressions reference valid capture groups.

    :param ast: Root AST to scan.
    :param ctx: Semantic context (unused currently but retained for symmetry).
    :raises UnknownGroupNumber: If a conditional targets a missing numbered group.
    :raises UnknownGroupName: If a conditional references an unknown named group.
    """
    from ...ast.nodes import CondGroupNum, CondGroupName, CondRecurse, Conditional

    # Build a complete map of all groups (number and name)
    all_groups_by_number: set[int] = set()
    all_groups_by_name: set[str] = set()

    def collect_groups(el: Element) -> None:
        if isinstance(el, Group):
            if el.capturing and el.index is not None:
                all_groups_by_number.add(el.index)
                if el.name:
                    all_groups_by_name.add(el.name)
            # Recurse into group content
            for branch in el.content.branches:
                for inner in branch.elements:
                    collect_groups(inner)
        elif isinstance(el, LookAround):
            for branch in el.content.branches:
                for inner in branch.elements:
                    collect_groups(inner)
        elif isinstance(el, Conditional):
            for branch in el.yes.branches:
                for inner in branch.elements:
                    collect_groups(inner)
            if el.no is not None:
                for branch in el.no.branches:
                    for inner in branch.elements:
                        collect_groups(inner)
        elif isinstance(el, Quantified):
            collect_groups(el.atom)

    # First pass: collect all groups
    for seq in ast.alternation.branches:
        for el in seq.elements:
            collect_groups(el)

    # Second pass: validate conditionals
    def validate_conditional_conditions(el: Element) -> None:
        if isinstance(el, Conditional):
            if el.condition is None:
                return

            # Validate numeric group references
            if isinstance(el.condition, CondGroupNum):
                # For absolute references, check if group exists
                if el.condition.absolute and el.condition.n > 0:
                    if el.condition.n not in all_groups_by_number:
                        s = el.span.start if el.span else None
                        e = el.span.end if el.span else None
                        raise UnknownGroupNumber(
                            f"Conditional references non-existent group {el.condition.n}",
                            s, e
                        )
                # For relative references, we could validate but they're context-dependent
                # Skip validation for relative refs for now

            # Validate named group references
            elif isinstance(el.condition, CondGroupName):
                # Skip special names
                if el.condition.name not in ('DEFINE', 'assert'):
                    if el.condition.name not in all_groups_by_name:
                        s = el.span.start if el.span else None
                        e = el.span.end if el.span else None
                        raise UnknownGroupName(
                            f"This token references a non-existent or invalid subpattern. Group '{el.condition.name}' does not exist",
                            s, e
                        )

            # CondRecurse doesn't need validation (it's checking recursion state at runtime)

            # Recurse into yes/no branches
            for branch in el.yes.branches:
                for inner in branch.elements:
                    validate_conditional_conditions(inner)
            if el.no is not None:
                for branch in el.no.branches:
                    for inner in branch.elements:
                        validate_conditional_conditions(inner)

        elif isinstance(el, Group):
            for branch in el.content.branches:
                for inner in branch.elements:
                    validate_conditional_conditions(inner)
        elif isinstance(el, LookAround):
            for branch in el.content.branches:
                for inner in branch.elements:
                    validate_conditional_conditions(inner)
        elif isinstance(el, Quantified):
            validate_conditional_conditions(el.atom)

    for seq in ast.alternation.branches:
        for el in seq.elements:
            validate_conditional_conditions(el)


# --- Quantifier validation -----------------------------------------------------


def validate_quantifier_stacking(ast: Regex, ctx: SemanticsContext) -> None:
    """Detect illegal quantifier stacking (``++``, ``*?+``, etc.).

    :param ast: Root AST to inspect.
    :param ctx: Semantic context providing access to the original pattern text.
    :raises PCREError: If a quantifier follows a non-repeatable item.
    """
    def check_sequence(elements: List[Element]) -> None:
        for el in elements:
            if isinstance(el, Quantified):
                if el.span is not None and el.span.end is not None:
                    pos = el.span.end
                    if pos < len(ctx.text):
                        nxt = ctx.text[pos]
                        if nxt in "+*?":
                            raise PCREError("Quantifier does not follow a repeatable item", pos, pos + 1)
                        # Also catch the case where lexer may have split a following
                        # quantifier into a Literal node (e.g., due to fallback):
                        # check the next non-zero-width element in this sequence.
                        # If it's a Literal of '+', '*', or '?', raise as well.
                        # We cannot easily access siblings here; this pass walks
                        # nested nodes, so we check raw text slice beyond 'pos'.
                        if ctx.text[pos:pos+1] in ['+', '*', '?']:
                            raise PCREError("Quantifier does not follow a repeatable item", pos, pos + 1)
            if isinstance(el, Group):
                for seq in el.content.branches:
                    check_sequence(seq.elements)
            if isinstance(el, LookAround):
                for seq in el.content.branches:
                    check_sequence(seq.elements)
            if isinstance(el, Conditional):
                for seq in el.yes.branches:
                    check_sequence(seq.elements)
                if el.no is not None:
                    for seq in el.no.branches:
                        check_sequence(seq.elements)
            if isinstance(el, Quantified):
                # already checked; also check inside
                check_sequence([el.atom])

    for seq in ast.alternation.branches:
        check_sequence(seq.elements)


# --- Fallback brace-quantifier detection --------------------------------------


def validate_fallback_brace_quantifiers(ast: Regex, ctx: SemanticsContext) -> None:
    """Detect brace quantifiers that were lexed as literals.

    Some invalid constructs fall back to literal tokens in the grammar. This
    pass re-scans suspicious ``{m,n}`` sequences to raise consistent
    :class:`PCREError` diagnostics.

    :param ast: Root AST to inspect.
    :param ctx: Semantic context providing access to raw source text.
    :raises PCREError: When a stray brace quantifier is detected.
    """
    def check_sequence(elements: List[Element]) -> None:
        for idx, el in enumerate(elements):
            if isinstance(el, Literal) and el.span is not None and getattr(el, 'value', None) == '{':
                start = el.span.start
                tail = ctx.text[start:]
                m = re.match(r"^\{[0-9]+(?:,[0-9]*)?\}[+?]?", tail)
                if m:
                    # Exclude Unicode property syntax like \p{...} / \P{...}
                    prop = False
                    if start >= 2 and ctx.text[start - 1] == '{' and ctx.text[start - 2] in ('p', 'P'):
                        if start >= 3 and ctx.text[start - 3] == '\\':
                            prop = True
                    if not prop:
                        q_end = start + len(m.group(0))
                        raise PCREError("Quantifier does not follow a repeatable item", start, q_end)
            # Recurse into structured nodes
            if isinstance(el, Group):
                for seq in el.content.branches:
                    check_sequence(seq.elements)
            if isinstance(el, LookAround):
                for seq in el.content.branches:
                    check_sequence(seq.elements)
            if isinstance(el, Quantified):
                check_sequence([el.atom])

    for seq in ast.alternation.branches:
        check_sequence(seq.elements)


# --- Quantifier range order ----------------------------------------------------


def validate_quantifier_range_order(ast: Regex, ctx: SemanticsContext) -> None:
    """Ensure ``{min,max}`` quantifiers use non-decreasing bounds.

    :param ast: Root AST to validate.
    :param ctx: Semantic context (unused, provided for API symmetry).
    :raises PCREError: When ``max < min``.
    """
    def walk(el: Element) -> None:
        if isinstance(el, Quantified):
            q = el.quantifier
            if q.maximum is not None and q.maximum < q.minimum:
                s = q.span.start if q.span else None
                e = q.span.end if q.span else None
                raise PCREError("The quantifier range is out of order", s, e)
            walk(el.atom)
            return
        if isinstance(el, Group):
            for seq in el.content.branches:
                for inner in seq.elements:
                    walk(inner)
            return
        if isinstance(el, LookAround):
            for seq in el.content.branches:
                for inner in seq.elements:
                    walk(inner)
            return
        if isinstance(el, Conditional):
            for seq in el.yes.branches:
                for inner in seq.elements:
                    walk(inner)
            if el.no is not None:
                for seq in el.no.branches:
                    for inner in seq.elements:
                        walk(inner)

    for seq in ast.alternation.branches:
        for el in seq.elements:
            walk(el)


# --- Character class shorthand range validation -------------------------------


def validate_no_shorthand_in_ranges(ast: Regex, ctx: SemanticsContext) -> None:
    """Disallow shorthand escapes on either side of a character-class range.

    :param ast: Root AST to validate.
    :param ctx: Semantic context (unused).
    :raises InvalidCharacterClass: When a range endpoint is a shorthand.
    """

    def walk(el: Element) -> None:
        if isinstance(el, CharacterClass):
            # Check for pattern: Literal('-') between shorthand or literal and shorthand
            items = el.items
            for i in range(len(items) - 2):
                # Check if we have: item - hyphen - item where at least one endpoint is shorthand
                item1 = items[i]
                item2 = items[i + 1]
                item3 = items[i + 2]

                # Check if middle item is a literal hyphen
                if isinstance(item2, Literal) and item2.value == '-':
                    # Check if either endpoint is a ClassShorthandNode or PosixCharacterClass
                    is_item1_shorthand = isinstance(item1, (ClassShorthandNode, PosixCharacterClass))
                    is_item3_shorthand = isinstance(item3, (ClassShorthandNode, PosixCharacterClass))

                    if is_item1_shorthand or is_item3_shorthand:
                        # This looks like an attempt to create a range with shorthand
                        s = el.span.start if el.span else None
                        e = el.span.end if el.span else None
                        raise InvalidCharacterClass(
                            "You cannot create a range with shorthand escape sequences",
                            s, e
                        )
            return

        # Recurse into nested structures
        if isinstance(el, Group):
            for seq in el.content.branches:
                for inner in seq.elements:
                    walk(inner)
        elif isinstance(el, LookAround):
            for seq in el.content.branches:
                for inner in seq.elements:
                    walk(inner)
        elif isinstance(el, Quantified):
            walk(el.atom)
        elif isinstance(el, Conditional):
            for seq in el.yes.branches:
                for inner in seq.elements:
                    walk(inner)
            if el.no is not None:
                for seq in el.no.branches:
                    for inner in seq.elements:
                        walk(inner)

    for seq in ast.alternation.branches:
        for el in seq.elements:
            walk(el)


# --- Character class range order ----------------------------------------------


def validate_character_range_order(ast: Regex, ctx: SemanticsContext) -> None:
    """Ensure character-class ranges are defined with ascending endpoints.

    :param ast: Root AST to validate.
    :param ctx: Semantic context (unused).
    :raises PCREError: If a range uses ``start > end`` ordering.
    """
    def literal_codepoint(lit: Literal) -> int | None:
        v = getattr(lit, 'value', '') or ''
        # Hex escapes like \xAB or \x{1234}
        m = re.match(r"^\\x([0-9A-Fa-f]{1,2})$", v)
        if m:
            return int(m.group(1), 16)
        m = re.match(r"^\\x\{([0-9A-Fa-f]{1,4})\}$", v)
        if m:
            return int(m.group(1), 16)
        # Octal: \\0.. or up to 3 octal digits (inside CC ambiguous treated octal)
        m = re.match(r"^\\([0-7]{1,3})$", v)
        if m:
            return int(m.group(1), 8)
        # Common short escapes
        escape_map = {'\\a': 7, '\\t': 9, '\\n': 10, '\\r': 13, '\\f': 12, '\\e': 27}
        if v in escape_map:
            return escape_map[v]
        # Single character
        if len(v) == 1:
            return ord(v)
        return None

    def walk(el: Element) -> None:
        if isinstance(el, CharacterClass):
            for item in el.items:
                if isinstance(item, CharacterClassRange):
                    s_cp = literal_codepoint(item.start)
                    e_cp = literal_codepoint(item.end)
                    if s_cp is not None and e_cp is not None and s_cp > e_cp:
                        s = item.span.start if item.span else None
                        e = item.span.end if item.span else None
                        raise PCREError("Character range is out of order", s, e)
            # Recurse into nothing else inside CC
            return
        if isinstance(el, Group):
            for seq in el.content.branches:
                for inner in seq.elements:
                    walk(inner)
            return
        if isinstance(el, LookAround):
            for seq in el.content.branches:
                for inner in seq.elements:
                    walk(inner)
            return
        if isinstance(el, Quantified):
            walk(el.atom)
            return
        if isinstance(el, Conditional):
            for seq in el.yes.branches:
                for inner in seq.elements:
                    walk(inner)
            if el.no is not None:
                for seq in el.no.branches:
                    for inner in seq.elements:
                        walk(inner)

    for seq in ast.alternation.branches:
        for el in seq.elements:
            walk(el)


# --- Options propagation -------------------------------------------------------


def propagate_options(ast: Regex, ctx: SemanticsContext) -> None:
    """Apply inline flag scopes to the semantic context.

    Inline option nodes remain in the tree for observability, but their effects
    are pushed onto the :class:`SemanticsContext` stack so nested elements inherit
    the correct configuration.

    :param ast: Root AST to traverse.
    :param ctx: Semantic context managing flag scopes.
    """
    def walk_sequence(elements: List[Element]) -> None:
        # We maintain a stack depth local to this sequence so we can unwind
        local_pushes: List[ScopeFlags] = []
        i = 0
        while i < len(elements):
            el = elements[i]
            # InlineOptions nodes are always kept in the AST for visibility,
            # but we apply their flags to the context for subsequent elements.
            if isinstance(el, InlineOptions):
                is_trailing = i == len(elements) - 1
                if not is_trailing:
                    # Apply flags to context for subsequent elements
                    sf = ScopeFlags(el.set_flags, el.unset_flags)
                    ctx.push_flags(sf)
                    local_pushes.append(sf)
                # Keep the node in the AST (don't remove it)
                i += 1
                continue
            if isinstance(el, Group):
                # Apply local group flags while walking children
                sf = ScopeFlags(el.local_set_flags, el.local_unset_flags)
                ctx.push_flags(sf)
                local_pushes.append(sf)
                for seq in el.content.branches:
                    walk_sequence(seq.elements)
                ctx.pop_flags()
                local_pushes.pop()
                i += 1
                continue
            if isinstance(el, LookAround):
                for seq in el.content.branches:
                    walk_sequence(seq.elements)
                i += 1
                continue
            if isinstance(el, Quantified):
                walk_sequence([el.atom])
                i += 1
                continue
            # Other node kinds: nothing to do other than advance
            i += 1
        # Unwind any non-trailing inline option pushes at the end of the sequence
        while local_pushes:
            ctx.pop_flags()
            local_pushes.pop()

    for seq in ast.alternation.branches:
        walk_sequence(seq.elements)


# --- Character class normalization -------------------------------------------


def normalize_character_classes(ast: Regex) -> None:
    """Replace character-class artefacts with semantic nodes.

    :param ast: Root AST to mutate.
    """
    def convert_ccchar_text(cc) -> Literal:
        val = cc.value
        # Recognize hex escape text like "\\x{1234}" or "\\xAB"
        if val.startswith('\\x'):
            return Literal(value=val, kind=LiteralKind.HEX, span=cc.span)
        # All other single characters (including ']', '-', '^', '[') become raw literals
        return Literal(value=val, kind=LiteralKind.RAW, span=cc.span)

    def walk_element(el: Element) -> Element:
        if isinstance(el, CharacterClass):
            new_items: List[CCItem] = []
            i = 0
            while i < len(el.items):
                item = el.items[i]
                # Drop a leading '[' that is immediately followed by a POSIX class token (it is syntax, not data)
                if isinstance(item, Literal) and getattr(item, 'value', None) == '[':
                    nxt = el.items[i + 1] if i + 1 < len(el.items) else None
                    if isinstance(nxt, PosixCharacterClass):
                        i += 1
                        continue
                if isinstance(item, CharacterClassRange):
                    new_items.append(item)
                elif isinstance(item, ClassShorthandNode):
                    # Unify CC shorthand with the outer ClassShorthand representation
                    new_items.append(ClassShorthandNode(shorthand=item.shorthand, property_name=item.property_name, span=item.span))
                else:
                    new_items.append(item)
                i += 1
            el.items = new_items
            return el
        if isinstance(el, Group):
            for seq in el.content.branches:
                seq.elements = [walk_element(e) for e in seq.elements]
        if isinstance(el, LookAround):
            for seq in el.content.branches:
                seq.elements = [walk_element(e) for e in seq.elements]
        if isinstance(el, Quantified):
            el.atom = walk_element(el.atom)
        if isinstance(el, Conditional):
            el.yes.branches = [replace(seq, elements=[walk_element(e) for e in seq.elements]) for seq in el.yes.branches]
            if el.no is not None:
                el.no.branches = [replace(seq, elements=[walk_element(e) for e in seq.elements]) for seq in el.no.branches]
        return el

    for seq in ast.alternation.branches:
        seq.elements = [walk_element(e) for e in seq.elements]


# --- Width analysis ------------------------------------------------------------


def compute_width(ast: Regex) -> None:
    """Annotate lookbehind constructs with width information.

    The pass infers minimum/maximum widths for each element and validates that
    lookbehind branches are fixed-width, raising :class:`VariableLengthLookbehind`
    when necessary.

    :param ast: Root AST to analyse.
    :raises VariableLengthLookbehind: If any lookbehind branch has variable width.
    """
    def width_of_element(el: Element) -> Tuple[int, Optional[int]]:
        if isinstance(el, Literal):
            return (1, 1)
        if isinstance(el, ClassShorthandNode):
            if el.shorthand.name == "NEWLINE_SEQUENCE":  # \R variable-width in PCRE
                return (1, None)
            return (1, 1)
        if isinstance(el, Dot):
            return (1, 1)
        if isinstance(el, CharacterClass):
            return (1, 1)
        if isinstance(el, WordBoundary) or isinstance(el, Anchor) or isinstance(el, ResetStartMatch) or isinstance(el, Callout):
            return (0, 0)
        if isinstance(el, Comment):
            # Comments are zero-width (ignored at match time)
            return (0, 0)
        if isinstance(el, OneDataUnit):
            return (1, 1)
        if isinstance(el, ExtendedUnicodeChar):
            # PCRE treats \X as an extended grapheme cluster (variable)
            return (1, None)
        if isinstance(el, Backref) or isinstance(el, NamedBackref):
            # width unknown (depends on prior content); use (0, None)
            return (0, None)
        if isinstance(el, SubroutineRef):
            return (0, None)
        if isinstance(el, Group):
            # alternation of sequences
            min_w = None
            max_w = 0
            for seq in el.content.branches:
                seq_min, seq_max = width_of_sequence(seq.elements)
                min_w = seq_min if min_w is None else min(min_w, seq_min)
                if seq_max is None:
                    max_w = None
                else:
                    if max_w is not None:
                        max_w = max(max_w, seq_max)
            return (min_w or 0, max_w)  # type: ignore[return-value]
        if isinstance(el, LookAround):
            # lookarounds are zero-width
            return (0, 0)
        if isinstance(el, Quantified):
            inner_min, inner_max = width_of_element(el.atom)
            q = el.quantifier
            min_w = inner_min * q.minimum
            if inner_max is None or q.maximum is None:
                max_w = None
            else:
                max_w = inner_max * q.maximum
            return (min_w, max_w)
        if isinstance(el, Conditional):
            yes_min, yes_max = width_of_sequence(el.yes.branches[0].elements)
            if el.no is None:
                # assume else-branch empty (0 width)
                min_w = min(0, yes_min)
                max_w = None if yes_max is None else max(0, yes_max)
                return (min_w, max_w)
            no_min, no_max = width_of_sequence(el.no.branches[0].elements)
            min_w = min(yes_min, no_min)
            max_w = None if (yes_max is None or no_max is None) else max(yes_max, no_max)
            return (min_w, max_w)
        return (0, None)

    def width_of_sequence(elements: List[Element]) -> Tuple[int, Optional[int]]:
        total_min = 0
        total_max: Optional[int] = 0
        for el in elements:
            el_min, el_max = width_of_element(el)
            total_min += el_min
            if total_max is None or el_max is None:
                total_max = None
            else:
                total_max += el_max
        return (total_min, total_max)

    # Validate lookbehind fixed width
    def validate_lookbehind(el: Element) -> None:
        if isinstance(el, LookAround) and el.kind.name.startswith("BEHIND"):
            for seq in el.content.branches:
                min_w, max_w = width_of_sequence(seq.elements)
                if max_w is None or min_w != max_w:
                    s = el.span.start if el.span else None
                    e = el.span.end if el.span else None
                    raise VariableLengthLookbehind("Lookbehind must be fixed width", s, e)
        if isinstance(el, Group):
            for seq in el.content.branches:
                for inner in seq.elements:
                    validate_lookbehind(inner)
        if isinstance(el, Quantified):
            validate_lookbehind(el.atom)
        if isinstance(el, Conditional):
            for seq in el.yes.branches:
                for inner in seq.elements:
                    validate_lookbehind(inner)
            if el.no is not None:
                for seq in el.no.branches:
                    for inner in seq.elements:
                        validate_lookbehind(inner)

    for seq in ast.alternation.branches:
        for el in seq.elements:
            validate_lookbehind(el)
