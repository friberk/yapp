"""Initial AST construction from ANTLR parse trees."""

from __future__ import annotations

from typing import List

from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener
import re

from ..ast.nodes import (
    Alternation,
    Anchor,
    AnchorType,
    Backref,
    Callout,
    CharacterClass,
    CCItem,
    Comment,
    PosixCharacterClass,
    CharacterClassRange,
    ClassShorthand,
    ClassShorthandNode,
    Conditional,
    Dot,
    DotMode,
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
    Quantified,
    Quantifier,
    QuantifierMode,
    Regex,
    ResetStartMatch,
    ScriptRun,
    Span,
    StartOption,
    SubroutineKind,
    SubroutineRef,
    UnresolvedNumericEscape,
    UTFMode,
    UTFOption,
    WordBoundary,
)
from grammar.PCRELexer import PCRELexer
from grammar.PCREParser import PCREParser


def _span(token) -> Span:
    if token is None:
        return Span(0, 0)
    start = token.start
    stop = token.stop + 1 if token.stop is not None else token.stop
    return Span(start, stop)


class ASTBuilder:
    """Builds semantic AST nodes directly from the ANTLR parse tree."""

    def __init__(self, text: str):
        self.text = text

    def build(self) -> Regex:
        """Parse the source text and return the initial :class:`Regex` tree."""
        input_stream = InputStream(self.text)
        lexer = PCRELexer(input_stream)
        tokens = CommonTokenStream(lexer)
        parser = PCREParser(tokens)
        # Raise immediately on any syntax error instead of recovering silently
        parser.removeErrorListeners()
        parser.addErrorListener(_PCREErrorListener())
        tree = parser.regex()
        return self._regex(tree)

    # --- Node constructors from parse contexts --------------------------------

    def _regex(self, ctx: PCREParser.RegexContext) -> Regex:
        start_opts = []
        for so_ctx in ctx.start_option():
            start_opts.append(self._start_option(so_ctx))
        alt = self._alternation(ctx.alternation())
        return Regex(start_options=start_opts, alternation=alt, span=self._ctx_span(ctx))

    def _start_option(self, ctx: PCREParser.Start_optionContext) -> StartOption:
        if ctx.newline_convention() is not None:
            return self._newline_convention(ctx.newline_convention())
        if ctx.bsr_option() is not None:
            return self._bsr_option(ctx.bsr_option())
        if ctx.utf_option() is not None:
            return self._utf_option(ctx.utf_option())
        if ctx.ucp_option() is not None:
            return self._ucp_option(ctx.ucp_option())
        if ctx.optimization_option() is not None:
            return self._optimization_option(ctx.optimization_option())
        if ctx.limit_option() is not None:
            return self._limit_option(ctx.limit_option())
        raise AssertionError("unreachable start_option")

    def _newline_convention(self, ctx: PCREParser.Newline_conventionContext) -> NewlineOption:
        text = ctx.getText()
        mapping = {
            "(*CR)": NewlineConvention.CR,
            "(*LF)": NewlineConvention.LF,
            "(*CRLF)": NewlineConvention.CRLF,
            "(*ANYCRLF)": NewlineConvention.ANYCRLF,
            "(*ANY)": NewlineConvention.ANY,
            "(*NUL)": NewlineConvention.NUL,
        }
        conv = mapping.get(text, NewlineConvention.CR)
        return NewlineOption(convention=conv, span=self._ctx_span(ctx))

    def _bsr_option(self, ctx: PCREParser.Bsr_optionContext) -> NewlineOption:
        text = ctx.getText()
        if "UNICODE" in text:
            return NewlineOption(convention=NewlineConvention.BSR_UNICODE, span=self._ctx_span(ctx))
        return NewlineOption(convention=NewlineConvention.BSR_ANYCRLF, span=self._ctx_span(ctx))

    def _utf_option(self, ctx: PCREParser.Utf_optionContext) -> UTFOption:
        text = ctx.getText()
        mapping = {
            "(*UTF)": UTFMode.UTF,
            "(*UTF8)": UTFMode.UTF8,
            "(*UTF16)": UTFMode.UTF16,
            "(*UTF32)": UTFMode.UTF32,
        }
        mode = mapping.get(text, UTFMode.UTF)
        return UTFOption(mode=mode, span=self._ctx_span(ctx))

    def _ucp_option(self, ctx: PCREParser.Ucp_optionContext) -> UTFOption:
        return UTFOption(mode=UTFMode.UCP, span=self._ctx_span(ctx))

    def _optimization_option(self, ctx: PCREParser.Optimization_optionContext) -> OptimizationOption:
        text = ctx.getText()
        if "AUTO_POSSESS" in text:
            return OptimizationOption(control=OptimizationControl.NO_AUTO_POSSESS, span=self._ctx_span(ctx))
        return OptimizationOption(control=OptimizationControl.NO_START_OPT, span=self._ctx_span(ctx))

    def _limit_option(self, ctx: PCREParser.Limit_optionContext) -> LimitOption:
        text = ctx.getText()
        num = int(ctx.number().getText())
        if "HEAP" in text:
            return LimitOption(limit_type=LimitType.HEAP, value=num, span=self._ctx_span(ctx))
        elif "MATCH" in text:
            return LimitOption(limit_type=LimitType.MATCH, value=num, span=self._ctx_span(ctx))
        return LimitOption(limit_type=LimitType.DEPTH, value=num, span=self._ctx_span(ctx))

    def _alternation(self, ctx: PCREParser.AlternationContext) -> Alternation:
        branches: List[Element] = []
        seqs = []
        for i in range(len(ctx.expr())):
            seqs.append(self._sequence(ctx.expr(i)))
        return Alternation(branches=seqs, span=self._ctx_span(ctx))

    def _sequence(self, ctx: PCREParser.ExprContext):
        seq_elems: List[Element] = []
        for el_ctx in ctx.element():
            seq_elems.append(self._element(el_ctx))
        # fold numeric ambiguous sequences like \\1, \\12 into a single placeholder
        seq_elems = self._merge_numeric_ambiguous(seq_elems)
        # Note: stray/stacked quantifiers are handled by the grammar; our custom
        # error listener raises a PCREError when they occur. Avoid additional
        # textual checks here to prevent false positives (e.g., on '\\p{L}+').
        from ..ast.nodes import Sequence

        return Sequence(elements=seq_elems, span=self._ctx_span(ctx))

    def _element(self, ctx: PCREParser.ElementContext) -> Element:
        if ctx.quantifiable_atom() is not None:
            atom = self._quantifiable_atom(ctx.quantifiable_atom())
            if ctx.quantifier() is not None:
                q = self._quantifier(ctx.quantifier())
                return Quantified(atom=atom, quantifier=q, span=self._ctx_span(ctx))
            return atom
        # non-quantifiable
        return self._nonquantifiable_atom(ctx.nonquantifiable_atom())

    def _quantifier(self, ctx: PCREParser.QuantifierContext) -> Quantifier:
        text = ctx.getText()
        # Handle simple quantifiers first: ?, +, * optionally followed by '+' (possessive) or '?' (lazy)
        if text and text[0] in "?+*":
            base = text[0]
            tail = text[1:] if len(text) > 1 else ""
            mode = QuantifierMode.GREEDY
            if tail == "+":
                mode = QuantifierMode.POSSESSIVE
            elif tail == "?":
                mode = QuantifierMode.LAZY
            if base == "?":
                return Quantifier(minimum=0, maximum=1, mode=mode, span=self._ctx_span(ctx))
            if base == "+":
                return Quantifier(minimum=1, maximum=None, mode=mode, span=self._ctx_span(ctx))
            # base == '*'
            return Quantifier(minimum=0, maximum=None, mode=mode, span=self._ctx_span(ctx))

        # Brace quantifiers: {n}, {n,}, {n,m} optionally followed by '+' (possessive) or '?' (lazy)
        # Find the closing brace to extract the numeric portion, ignoring a trailing mode char.
        close_idx = text.rfind('}')
        mode = QuantifierMode.GREEDY
        if close_idx != len(text) - 1 and close_idx == len(text) - 2:
            # One extra trailing char after '}'
            trailing = text[-1]
            if trailing == '+':
                mode = QuantifierMode.POSSESSIVE
            elif trailing == '?':
                mode = QuantifierMode.LAZY
        if close_idx == -1:
            # Defensive: grammar should not allow this, but fall back safely
            inside = ""
        else:
            inside = text[1:close_idx]
        if "," in inside:
            a, b = inside.split(",", 1)
            a = a.strip()
            b = b.strip()
            if b == "":
                return Quantifier(minimum=int(a), maximum=None, mode=mode, span=self._ctx_span(ctx))
            return Quantifier(minimum=int(a), maximum=int(b), mode=mode, span=self._ctx_span(ctx))
        return Quantifier(minimum=int(inside), maximum=int(inside), mode=mode, span=self._ctx_span(ctx))

    def _quantifiable_atom(self, ctx: PCREParser.Quantifiable_atomContext) -> Element:
        if ctx.literal() is not None:
            return self._literal(ctx.literal())
        if ctx.character_class() is not None:
            return self._character_class(ctx.character_class())
        if ctx.capture() is not None:
            return self._capture(ctx.capture())
        if ctx.non_capture() is not None:
            return self._non_capture(ctx.non_capture())
        if ctx.backreference() is not None:
            return self._backreference(ctx.backreference())
        if ctx.subroutine_reference() is not None:
            return self._subroutine_reference(ctx.subroutine_reference())
        if ctx.conditional() is not None:
            return self._conditional(ctx.conditional())
        if ctx.script_run() is not None:
            return self._script_run(ctx.script_run())
        if ctx.Dot() is not None:
            return Dot(mode=DotMode.ANY_EXCEPT_NEWLINE, span=self._ctx_span(ctx))
        if ctx.shared_atom() is not None:
            return self._shared_atom(ctx.shared_atom())
        raise AssertionError("unreachable")

    def _script_run(self, ctx: PCREParser.Script_runContext) -> ScriptRun:
        text = ctx.getText()
        content = self._alternation(ctx.alternation())
        atomic = "asr" in text.lower() or "atomic" in text.lower()
        return ScriptRun(content=content, atomic=atomic, span=self._ctx_span(ctx))

    def _nonquantifiable_atom(self, ctx: PCREParser.Nonquantifiable_atomContext) -> Element:
        if ctx.look_around() is not None:
            return self._look_around(ctx.look_around())
        if ctx.comment() is not None:
            # Comments are zero-width; extract the text for debugging/display
            text = ctx.comment().getText()
            return Comment(text=text, span=self._ctx_span(ctx.comment()))
        if ctx.option() is not None:
            # Inline options node; propagation later
            set_flags, unset_flags = self._option(ctx.option())
            return InlineOptions(set_flags=set_flags, unset_flags=unset_flags, span=self._ctx_span(ctx.option()))
        if ctx.backtrack_control() is not None:
            return self._backtrack_control(ctx.backtrack_control())
        if ctx.callout() is not None:
            return self._callout(ctx.callout())
        if ctx.Caret() is not None:
            return Anchor(kind=AnchorType.CARET, span=self._ctx_span(ctx))
        if ctx.StartOfSubject() is not None:
            return Anchor(kind=AnchorType.START_OF_SUBJECT, span=self._ctx_span(ctx))
        if ctx.WordBoundary() is not None:
            return WordBoundary(negative=False, span=self._ctx_span(ctx))
        if ctx.NonWordBoundary() is not None:
            return WordBoundary(negative=True, span=self._ctx_span(ctx))
        if ctx.EndOfSubjectOrLine() is not None:
            return Anchor(kind=AnchorType.END_OF_SUBJECT_OR_LINE, span=self._ctx_span(ctx))
        if ctx.EndOfSubjectOrLineEndOfSubject() is not None:
            return Anchor(kind=AnchorType.END_OF_SUBJECT_Z, span=self._ctx_span(ctx))
        if ctx.EndOfSubject() is not None:
            return Anchor(kind=AnchorType.ABSOLUTE_END_OF_SUBJECT, span=self._ctx_span(ctx))
        if ctx.PreviousMatchInSubject() is not None:
            return Anchor(kind=AnchorType.PREVIOUS_MATCH, span=self._ctx_span(ctx))
        if ctx.ResetStartMatch() is not None:
            return ResetStartMatch(span=self._ctx_span(ctx))
        if ctx.OneDataUnit() is not None:
            return OneDataUnit(span=self._ctx_span(ctx))
        if ctx.ExtendedUnicodeChar() is not None:
            return ExtendedUnicodeChar(span=self._ctx_span(ctx))
        raise AssertionError("unreachable non-quantifiable atom")

    def _shared_atom(self, ctx: PCREParser.Shared_atomContext) -> Element:
        # Convert common shorthands outside CC
        tok = ctx.start
        text = tok.text
        mapping = {
            "\\d": ClassShorthand.DECIMAL_DIGIT,
            "\\D": ClassShorthand.NOT_DECIMAL_DIGIT,
            "\\h": ClassShorthand.HORIZONTAL_WHITE_SPACE,
            "\\H": ClassShorthand.NOT_HORIZONTAL_WHITE_SPACE,
            "\\N": ClassShorthand.NOT_NEWLINE,
            "\\R": ClassShorthand.NEWLINE_SEQUENCE,
            "\\s": ClassShorthand.WHITE_SPACE,
            "\\S": ClassShorthand.NOT_WHITE_SPACE,
            "\\v": ClassShorthand.VERTICAL_WHITE_SPACE,
            "\\V": ClassShorthand.NOT_VERTICAL_WHITE_SPACE,
            "\\w": ClassShorthand.WORD_CHAR,
            "\\W": ClassShorthand.NOT_WORD_CHAR,
        }
        if text in mapping:
            return ClassShorthandNode(shorthand=mapping[text], span=self._ctx_span(ctx))
        # Unicode property shorthands: \p{...} and \P{...}
        m_prop = re.match(r"^\\([pP])\{([^}]*)\}$", text)
        if m_prop:
            name = m_prop.group(2)
            if m_prop.group(1) == 'p':
                return ClassShorthandNode(shorthand=ClassShorthand.PROPERTY, property_name=name, span=self._ctx_span(ctx))
            else:
                return ClassShorthandNode(shorthand=ClassShorthand.NOT_PROPERTY, property_name=name, span=self._ctx_span(ctx))
        # numeric ambiguous as a single Quoted token like "\\1" → unresolved numeric escape
        if text.startswith("\\") and len(text) >= 2 and text[1].isdigit() and text[1] != '0':
            m = re.match(r"\\([1-9][0-9]*)", text)
            if m:
                return UnresolvedNumericEscape(digits=m.group(1), in_character_class=False, span=self._ctx_span(ctx))
        # Control/escape etc. treat as literal types; lexer already classified
        return Literal(value=text, kind=LiteralKind.QUOTED, span=self._ctx_span(ctx))

    def _literal(self, ctx: PCREParser.LiteralContext) -> Element:
        tok = ctx.start
        text = tok.text
        # Allow '+' '?' '*' as literals only inside character classes. Outside CC,
        # grammar should prevent them from reaching here as literals following an atom.
        # Recognize hex escapes outside character classes
        if text.startswith("\\x"):
            # ensure bounded form is valid for quantification rules
            m = re.match(r"^\\x(?:[0-9A-Fa-f]{1,2}|\{[0-9A-Fa-f]{1,4}\})$", text)
            if not m:
                from ..errors import InvalidHexEscape

                raise InvalidHexEscape(f"Invalid hex escape {text}", self._ctx_span(ctx).start, self._ctx_span(ctx).end)
            return Literal(value=text, kind=LiteralKind.HEX, span=self._ctx_span(ctx))
        # Recognize octal brace escapes \o{ddd}
        if text.startswith("\\o{"):
            return Literal(value=text, kind=LiteralKind.OCTAL, span=self._ctx_span(ctx))
        # If Quoted looks like a numeric ambiguous backreference (e.g., "\\1", "\\12"),
        # create an unresolved numeric escape to be resolved later.
        if text.startswith("\\") and len(text) >= 2 and text[1].isdigit() and text[1] != '0':
            m = re.match(r"\\([1-9][0-9]*)", text)
            if m:
                return UnresolvedNumericEscape(digits=m.group(1), in_character_class=False, span=self._ctx_span(ctx))
        # Quoted forms are handled as literals
        return Literal(value=text, kind=LiteralKind.RAW, span=self._ctx_span(ctx))

    def _character_class(self, ctx: PCREParser.Character_classContext) -> CharacterClass:
        negated = ctx.Caret() is not None
        items: List[CCItem] = []

        # first item can be special: ']' or '-' literal
        fctx = ctx.first_cc_item()
        first_items = self._cc_item_or_special_first(fctx)
        items.extend(first_items)

        # tail items
        tail = ctx.cc_tail()
        for cci in tail.cc_item():
            items.extend(self._cc_item(cci))
        # trailing hyphen literal allowed
        if hasattr(tail, "Hyphen") and tail.Hyphen() is not None:
            # Tail Hyphen returns a TerminalNode; use its symbol
            hy = tail.Hyphen()
            sym = hy.getSymbol() if hasattr(hy, "getSymbol") else getattr(hy, "symbol", None)
            sp = self._token_span(sym) if sym is not None else self._ctx_span(tail)
            items.append(Literal(value='-', kind=LiteralKind.RAW, span=sp))

        return CharacterClass(negated=negated, items=items, span=self._ctx_span(ctx))

    def _cc_item_or_special_first(self, ctx: PCREParser.First_cc_itemContext) -> List[CCItem]:
        if ctx.CharacterClassEnd() is not None:
            tn = ctx.CharacterClassEnd()
            sym = tn.getSymbol() if hasattr(tn, "getSymbol") else getattr(tn, "symbol", None)
            sp = self._token_span(sym) if sym is not None else self._ctx_span(ctx)
            return [Literal(value=']', kind=LiteralKind.RAW, span=sp)]
        if ctx.Hyphen() is not None:
            tn = ctx.Hyphen()
            sym = tn.getSymbol() if hasattr(tn, "getSymbol") else getattr(tn, "symbol", None)
            sp = self._token_span(sym) if sym is not None else self._ctx_span(ctx)
            return [Literal(value='-', kind=LiteralKind.RAW, span=sp)]
        return self._cc_item(ctx.cc_item())

    def _cc_item(self, ctx: PCREParser.Cc_itemContext) -> List[CCItem]:
        if ctx.cc_range() is not None:
            r = ctx.cc_range()
            start_items = self._cc_literal(r.cc_literal(0))
            end_items = self._cc_literal(r.cc_literal(1))
            # choose first literal char from sides
            s = self._first_cc_char(start_items)
            e = self._first_cc_char(end_items)
            return [CharacterClassRange(start=s, end=e, span=self._ctx_span(ctx))]
        if ctx.cc_atom() is not None:
            a = ctx.cc_atom()
            if a.shared_atom() is not None:
                node = self._shared_atom(a.shared_atom())
                if isinstance(node, ClassShorthandNode):
                    return [ClassShorthandNode(shorthand=node.shorthand, property_name=node.property_name, span=node.span)]
                return [Literal(value=node.value, kind=LiteralKind.RAW, span=node.span)]  # type: ignore[attr-defined]
            if a.POSIXNamedSet() is not None or a.POSIXNegatedNamedSet() is not None:
                text = a.start.text
                # In CC/CC_FIRST modes, token text is of the form ':name:]' or ':^name:]'
                m = re.match(r'^:(\^)?([A-Za-z0-9_]+):\]$', text)
                if m:
                    neg = bool(m.group(1))
                    name = m.group(2)
                else:
                    # best-effort fallback
                    neg = text.startswith(':^')
                    name = text[(2 if neg else 1):-2]
                return [PosixCharacterClass(name=name, negated=neg, span=self._ctx_span(a))]
            if a.cc_literal() is not None:
                return self._cc_literal(a.cc_literal())
        return []

    def _cc_literal(self, ctx: PCREParser.Cc_literalContext) -> List[CCItem]:
        tok = ctx.start
        text = tok.text
        if ctx.Dot() is not None:
            return [Literal(value='.', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.CharacterClassStart() is not None:
            return [Literal(value='[', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.Caret() is not None:
            return [Literal(value='^', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.QuestionMark() is not None:
            return [Literal(value='?', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.Plus() is not None:
            return [Literal(value='+', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.Star() is not None:
            return [Literal(value='*', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.WordBoundary() is not None:
            return [Literal(value='\b', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.EndOfSubjectOrLine() is not None:
            return [Literal(value='$', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.Pipe() is not None:
            return [Literal(value='|', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.OpenParen() is not None:
            return [Literal(value='(', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.CloseParen() is not None:
            return [Literal(value=')', kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        if ctx.NumericAmbiguousCC() is not None or ctx.OctalCharStrict0CC() is not None:
            return [Literal(value=text, kind=LiteralKind.RAW, span=self._ctx_span(ctx))]
        # Handle octal brace escapes \o{ddd} (from shared_literal)
        if text.startswith("\\o{"):
            return [Literal(value=text, kind=LiteralKind.OCTAL, span=self._ctx_span(ctx))]
        # shared_literal path
        return [Literal(value=text, kind=LiteralKind.RAW, span=self._ctx_span(ctx))]

    def _first_cc_char(self, items: List[CCItem]) -> Literal:
        for it in items:
            if isinstance(it, Literal):
                return it
        # fallback: treat as literal text
        return Literal(value="", kind=LiteralKind.RAW, span=None)

    def _merge_numeric_ambiguous(self, elems: List[Element]) -> List[Element]:
        merged: List[Element] = []
        i = 0
        n = len(elems)
        while i < n:
            el = elems[i]
            if isinstance(el, Literal) and el.value == "\\":
                # accumulate following digit literals
                j = i + 1
                digits = ""
                while j < n and isinstance(elems[j], Literal) and len(elems[j].value) == 1 and elems[j].value.isdigit():
                    digits += elems[j].value
                    j += 1
                if digits and digits[0] in "123456789":
                    # extend span to cover consumed digits
                    new_end = el.span.end if el.span else None
                    if new_end is not None and j - 1 >= i + 1:
                        last = elems[j - 1]
                        if getattr(last, 'span', None) is not None:
                            new_end = max(new_end, last.span.end)
                    new_span = Span(el.span.start, new_end) if el.span and new_end is not None else el.span
                    merged.append(UnresolvedNumericEscape(digits=digits, in_character_class=False, span=new_span))
                    i = j
                    continue
            # Merge a previously produced single-digit unresolved (from a Quoted token like "\\1")
            if isinstance(el, UnresolvedNumericEscape):
                j = i + 1
                extra = ""
                while j < n and isinstance(elems[j], Literal) and len(elems[j].value) == 1 and elems[j].value.isdigit():
                    extra += elems[j].value
                    j += 1
                if extra:
                    # extend span to cover the additional digits
                    new_end = el.span.end if el.span else None
                    if new_end is not None and j - 1 >= i + 1:
                        last = elems[j - 1]
                        if getattr(last, 'span', None) is not None:
                            new_end = max(new_end, last.span.end)
                    new_span = Span(el.span.start, new_end) if el.span and new_end is not None else el.span
                    merged.append(UnresolvedNumericEscape(digits=el.digits + extra, in_character_class=el.in_character_class, span=new_span))
                    i = j
                    continue
            merged.append(el)
            i += 1
        return merged

    def _capture(self, ctx: PCREParser.CaptureContext) -> Group:
        name = None
        if ctx.LessThan() is not None and ctx.name() is not None:
            name = ctx.name().getText()
        if ctx.SingleQuote(0) is not None and ctx.name() is not None:
            name = ctx.name().getText()
        content = self._alternation(ctx.alternation())
        # Record group start position as early as possible by using ctx.start.start
        sp = self._ctx_span(ctx)
        return Group(content=content, capturing=True, name=name, span=sp)

    def _non_capture(self, ctx: PCREParser.Non_captureContext) -> Group:
        content = self._alternation(ctx.alternation())
        branch_reset = ctx.Pipe() is not None  # (?|...)
        atomic = ctx.GreaterThan() is not None  # (?>...)
        set_flags, unset_flags = set(), set()
        if ctx.option_flags() is not None:
            # (?imx:...) already separated in grammar as option_flags Colon alternation
            # Here, we capture flags to apply as local overrides
            flags_text = ctx.option_flags().getText() if hasattr(ctx.option_flags(), 'getText') else ""
            set_flags = set(self._flags_from(flags_text))
        return Group(
            content=content,
            capturing=False,
            atomic=atomic,
            branch_reset=branch_reset,
            span=self._ctx_span(ctx),
            local_set_flags=set_flags,
            local_unset_flags=unset_flags,
        )

    def _option(self, ctx: PCREParser.OptionContext):
        set_flags, unset_flags = set(), set()
        text = ctx.getText()
        # Normalize to (? [ - ] ) fragments
        inner = text[2:-1]
        if inner.startswith("-"):
            unset_flags |= set(self._flags_from(inner[1:]))
        elif "-" in inner:
            left, right = inner.split("-", 1)
            set_flags |= set(self._flags_from(left))
            unset_flags |= set(self._flags_from(right))
        else:
            set_flags |= set(self._flags_from(inner))
        return set_flags, unset_flags

    def _flags_from(self, s: str):
        mapping = {
            "i": Flag.I,
            "J": Flag.J,
            "m": Flag.M,
            "s": Flag.S,
            "U": Flag.U,
            "x": Flag.X,
        }
        for ch in s:
            if ch in mapping:
                yield mapping[ch]

    def _look_around(self, ctx: PCREParser.Look_aroundContext) -> LookAround:
        # Parse the alternation content
        alt = self._alternation(ctx.alternation())

        # Determine the kind of lookaround based on which tokens are present
        # (?=...)  - positive lookahead: Equals but no LessThan
        # (?!...)  - negative lookahead: Exclamation but no LessThan
        # (?<=...) - positive lookbehind: LessThan and Equals
        # (?<!...) - negative lookbehind: LessThan and Exclamation

        if ctx.LessThan() is not None:
            # Lookbehind
            if ctx.Equals() is not None:
                kind = LookKind.BEHIND_POSITIVE
            else:
                kind = LookKind.BEHIND_NEGATIVE
        else:
            # Lookahead
            if ctx.Equals() is not None:
                kind = LookKind.AHEAD_POSITIVE
            else:
                kind = LookKind.AHEAD_NEGATIVE

        return LookAround(kind=kind, content=alt, span=self._ctx_span(ctx))

    def _backreference(self, ctx: PCREParser.BackreferenceContext) -> Element:
        # Create placeholder where necessary; final resolution in semantic pass
        if ctx.numeric_ambiguous() is not None:
            text = ctx.numeric_ambiguous().getText()
            digits = text[1:]  # strip leading backslash
            return UnresolvedNumericEscape(digits=digits, in_character_class=False, span=self._ctx_span(ctx))
        if ctx.NamedReferenceStartK() is not None:
            # \k<name> or \k'name' or \k{name}
            if ctx.name() is not None:
                return NamedBackref(name=ctx.name().getText(), span=self._ctx_span(ctx))
        if ctx.SubroutineOrBackrefStartG() is not None:
            # \gn, \g{n}, \g{-n}, \g{name}
            if ctx.name() is not None:
                # \g{name}
                return NamedBackref(name=ctx.name().getText(), span=self._ctx_span(ctx))
            if ctx.number() is not None:
                num = int(ctx.number().getText())
                if ctx.Hyphen() is not None:
                    # \g{-n} - relative backref (store as negative index)
                    return Backref(index=-num, span=self._ctx_span(ctx))
                # \gn or \g{n} - absolute backref
                return Backref(index=num, span=self._ctx_span(ctx))
        # Python style (?P=name)
        if ctx.PUC() is not None:
            return NamedBackref(name=ctx.name().getText(), span=self._ctx_span(ctx))
        return UnresolvedNumericEscape(digits="", in_character_class=False, span=self._ctx_span(ctx))

    def _subroutine_reference(self, ctx: PCREParser.Subroutine_referenceContext) -> SubroutineRef:
        if ctx.RUC() is not None and ctx.number() is None and ctx.Ampersand() is None:
            return SubroutineRef(kind=SubroutineKind.RECURSE, span=self._ctx_span(ctx))
        if ctx.number() is not None and ctx.Plus() is None and ctx.Hyphen() is None:
            return SubroutineRef(kind=SubroutineKind.ABSOLUTE, n=int(ctx.number().getText()), span=self._ctx_span(ctx))
        if ctx.Plus() is not None or ctx.Hyphen() is not None:
            sign = 1 if ctx.Plus() is not None else -1
            return SubroutineRef(kind=SubroutineKind.RELATIVE, n=sign * int(ctx.number().getText()), span=self._ctx_span(ctx))
        if ctx.Ampersand() is not None:
            return SubroutineRef(kind=SubroutineKind.NAMED, name=ctx.name().getText(), span=self._ctx_span(ctx))
        if ctx.PUC() is not None and ctx.GreaterThan() is not None:
            return SubroutineRef(kind=SubroutineKind.PYTHON_NAMED, name=ctx.name().getText(), span=self._ctx_span(ctx))
        if ctx.SubroutineOrBackrefStartG() is not None:
            if ctx.name() is not None:
                return SubroutineRef(kind=SubroutineKind.NAMED, name=ctx.name().getText(), span=self._ctx_span(ctx))
            # numeric forms including + and -
            if ctx.number() is not None:
                num = int(ctx.number().getText())
                if ctx.Plus() is not None:
                    return SubroutineRef(kind=SubroutineKind.RELATIVE, n=+num, span=self._ctx_span(ctx))
                if ctx.Hyphen() is not None:
                    return SubroutineRef(kind=SubroutineKind.RELATIVE, n=-num, span=self._ctx_span(ctx))
                return SubroutineRef(kind=SubroutineKind.ABSOLUTE, n=num, span=self._ctx_span(ctx))
        return SubroutineRef(kind=SubroutineKind.RECURSE, span=self._ctx_span(ctx))

    def _conditional(self, ctx: PCREParser.ConditionalContext) -> Conditional:
        from ..ast.nodes import CondGroupNum, CondGroupName, CondRecurse, CondAssert

        cond = None

        # Check for recursion conditions FIRST: (?(R), (?(Rn), (?(R&name)
        # Must check before numeric conditions since (?(R1) has both RUC and number
        if ctx.RUC() is not None:
            if ctx.number() is not None:
                # (?(Rn) - specific group recursion
                cond = CondRecurse(n=int(ctx.number().getText()))
            elif ctx.Ampersand() is not None and ctx.name() is not None:
                # (?(R&name) - named recursion
                cond = CondRecurse(name=ctx.name().getText())
            else:
                # (?(R) - overall recursion
                cond = CondRecurse()

        # Check for DEFINE: (?(DEFINE)...)
        elif ctx.DUC() is not None and ctx.EUC(0) is not None and ctx.FUC() is not None:
            # (?(DEFINE)...)
            cond = CondGroupName(name="DEFINE")

        # Check for assert condition: (?(assert)...)
        elif ctx.ALC() is not None and ctx.SLC(0) is not None:
            # (?(assert)...)
            cond = CondGroupName(name="assert")

        # Check for named conditions: (?(<name>), (?('name')
        elif ctx.LessThan() is not None and ctx.GreaterThan() is not None and ctx.name() is not None:
            # (?(<name>)...)
            cond = CondGroupName(name=ctx.name().getText())
        elif ctx.SingleQuote(0) is not None and ctx.SingleQuote(1) is not None and ctx.name() is not None:
            # (?('name')...)
            cond = CondGroupName(name=ctx.name().getText())

        # Check for numeric conditions: (?(n), (?(+n), (?(-n)
        elif ctx.number() is not None:
            n = int(ctx.number().getText())
            if ctx.Plus() is not None:
                # Relative positive
                cond = CondGroupNum(absolute=False, n=n)
            elif ctx.Hyphen() is not None:
                # Relative negative
                cond = CondGroupNum(absolute=False, n=-n)
            else:
                # Absolute
                cond = CondGroupNum(absolute=True, n=n)

        # Check for bare name condition: (?(name)...
        elif ctx.name() is not None:
            # (?(name)...)
            cond = CondGroupName(name=ctx.name().getText())

        # Parse yes and no branches
        # The grammar allows: (?(cond)alternation) or (?(cond)alternation|alternation)
        # But typically, (?(cond)yes|no) is parsed as a single alternation with 2 branches
        # We need to extract yes and no from the alternation
        alt = self._alternation(ctx.alternation(0))

        # If there's a second alternation in grammar, use it as no branch
        if len(ctx.alternation()) > 1:
            yes = alt
            no = self._alternation(ctx.alternation(1))
        # Otherwise, if the alternation has exactly 2 branches, split them into yes/no
        elif len(alt.branches) == 2:
            yes = Alternation(branches=[alt.branches[0]], span=alt.branches[0].span)
            no = Alternation(branches=[alt.branches[1]], span=alt.branches[1].span)
        # If only 1 branch, that's the yes branch (no else)
        else:
            yes = alt
            no = None

        return Conditional(condition=cond, yes=yes, no=no, span=self._ctx_span(ctx))

    def _backtrack_control(self, ctx: PCREParser.Backtrack_controlContext):
        from ..ast.nodes import BacktrackControl, BacktrackControlKind

        text = ctx.getText()
        kind = None
        name = None
        if text.startswith("(*ACCEPT)"):
            kind = BacktrackControlKind.ACCEPT
        elif text.startswith("(*F") or text.startswith("(*FAIL)"):
            kind = BacktrackControlKind.FAIL
        elif text.startswith("(*MARK:") or text.startswith("(*:"):
            kind = BacktrackControlKind.MARK
            name = text[text.find(":") + 1 : -1]
        elif text.startswith("(*COMMIT)"):
            kind = BacktrackControlKind.COMMIT
        elif text.startswith("(*PRUNE"):
            kind = BacktrackControlKind.PRUNE
            if ":" in text:
                name = text[text.find(":") + 1 : -1]
        elif text.startswith("(*SKIP"):
            kind = BacktrackControlKind.SKIP
            if ":" in text:
                name = text[text.find(":") + 1 : -1]
        elif text.startswith("(*THEN"):
            kind = BacktrackControlKind.THEN
            if ":" in text:
                name = text[text.find(":") + 1 : -1]
        return BacktrackControl(kind=kind, name=name, span=self._ctx_span(ctx))

    def _callout(self, ctx: PCREParser.CalloutContext) -> Callout:
        if ctx.number() is not None:
            return Callout(number=int(ctx.number().getText()), span=self._ctx_span(ctx))
        # Named callouts: (?C'name') or (?C"name")
        if ctx.NamedCalloutSingle() is not None:
            text = ctx.NamedCalloutSingle().getText()
            # Extract name from (?C'name')
            name = text[4:-2]  # Skip (?C' and ')
            return Callout(name=name, quote_style="'", span=self._ctx_span(ctx))
        if ctx.NamedCalloutDouble() is not None:
            text = ctx.NamedCalloutDouble().getText()
            # Extract name from (?C"name")
            name = text[4:-2]  # Skip (?C" and ")
            return Callout(name=name, quote_style='"', span=self._ctx_span(ctx))
        return Callout(span=self._ctx_span(ctx))

    # --- Utilities --------------------------------------------------------------

    def _ctx_span(self, ctx) -> Span:
        start = ctx.start.start if ctx.start is not None else 0
        end = ctx.stop.stop + 1 if ctx.stop is not None else start
        return Span(start, end)

    def _token_span(self, tok) -> Span:
        return Span(tok.start, tok.stop + 1)

    def _text_between(self, start: int, end: int) -> str:
        return self.text[start:end]



class _PCREErrorListener(ErrorListener):
    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):  # type: ignore[override]
        from ..errors import PCREError
        start = getattr(offendingSymbol, 'start', None)
        stop = getattr(offendingSymbol, 'stop', None)
        end = (stop + 1) if stop is not None else start
        raise PCREError("Syntax error", start, end)
