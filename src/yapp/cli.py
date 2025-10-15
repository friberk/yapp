from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Iterable, List, Optional, Tuple

from .ast.nodes import (
    Alternation,
    Anchor,
    AnchorType,
    Backref,
    Callout,
    CharacterClassRange,
    PosixCharacterClass,
    CharacterClass,
    ClassShorthand,
    ClassShorthandNode,
    Conditional,
    Dot,
    ExtendedUnicodeChar,
    Group,
    InlineOptions,
    Literal,
    LiteralKind,
    LookAround,
    LookKind,
    NamedBackref,
    OneDataUnit,
    Quantified,
    Quantifier,
    QuantifierMode,
    Regex,
    ResetStartMatch,
    SubroutineKind,
    SubroutineRef,
    UnresolvedNumericEscape,
    WordBoundary,
)
from .ast.serialize import to_serializable
from .errors import PCREError
from .parse import parse_regex, ParserOptions


def supports_color(stream) -> bool:
    return stream.isatty() and os.environ.get("NO_COLOR") is None


class Colors:
    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.reset = "\033[0m" if enabled else ""
        self.dim = "\033[2m" if enabled else ""
        self.bold = "\033[1m" if enabled else ""
        self.cyan = "\033[36m" if enabled else ""
        self.yellow = "\033[33m" if enabled else ""
        self.magenta = "\033[35m" if enabled else ""
        self.green = "\033[32m" if enabled else ""
        self.blue = "\033[34m" if enabled else ""

    def wrap(self, s: str, color: str) -> str:
        if not self.enabled:
            return s
        return f"{color}{s}{self.reset}"


def format_quantifier(q: Quantifier) -> str:
    mode = {QuantifierMode.GREEDY: "", QuantifierMode.LAZY: "?", QuantifierMode.POSSESSIVE: "+"}[q.mode]
    if q.minimum == 0 and q.maximum == 1:
        return f"?{mode}"
    if q.minimum == 1 and q.maximum is None:
        return f"+{mode}"
    if q.minimum == 0 and q.maximum is None:
        return f"*{mode}"
    if q.maximum is None:
        return f"{{{q.minimum},}}{mode}"
    if q.minimum == q.maximum:
        return f"{{{q.minimum}}}{mode}"
    return f"{{{q.minimum},{q.maximum}}}{mode}"


def pp(
    ast: Regex,
    use_color: bool = True,
    show_spans: bool = False,
    max_depth: Optional[int] = None,
    minimal: bool = False,
    source_text: Optional[str] = None,
) -> str:
    c = Colors(use_color)

    lines: List[str] = []

    def add_line(prefix: str, connector: str, text: str) -> None:
        if prefix:
            lines.append(f"{prefix}{connector}{text}")
        else:
            lines.append(text)

    def fmt_span(node) -> str:
        if not show_spans or getattr(node, "span", None) is None:
            return ""
        s = node.span.start
        e = node.span.end
        return c.wrap(f" [{s},{e}]", c.dim)

    def node_label(node) -> str:
        tname = node.__class__.__name__
        return c.wrap(tname, c.cyan)

    def _text_for(node) -> str:
        if source_text is None or getattr(node, "span", None) is None:
            return ""
        return source_text[node.span.start:node.span.end]

    def el_details(node) -> str:
        if minimal:
            t = _text_for(node)
            return c.wrap(f' "{t}"' if t else "", c.yellow)
        if isinstance(node, Literal):
            val = node.value
            return c.wrap(f' "{val}"', c.yellow)
        if isinstance(node, ClassShorthandNode):
            n = node.shorthand.name
            extra = f"{{{node.property_name}}}" if node.property_name else ""
            return c.wrap(f" {n}{extra}", c.yellow)
        if isinstance(node, CharacterClass):
            return c.wrap(" negated" if node.negated else "", c.dim)
        if isinstance(node, Quantified):
            return c.wrap(f" × {format_quantifier(node.quantifier)}", c.magenta)
        if isinstance(node, Group):
            caps = "capturing" if node.capturing else "non-capturing"
            parts = [caps]
            if node.index is not None:
                parts.append(f"# {node.index}")
            if node.name:
                parts.append(f'name="{node.name}"')
            if node.atomic:
                parts.append("atomic")
            if node.branch_reset:
                parts.append("branch-reset")
            return c.wrap(" (" + ", ".join(parts) + ")", c.dim)
        if isinstance(node, LookAround):
            return c.wrap(f" {node.kind.name}", c.dim)
        if isinstance(node, Anchor):
            return c.wrap(f" {node.kind.name}", c.dim)
        if isinstance(node, WordBoundary):
            return c.wrap(" NEG" if node.negative else "", c.dim)
        if isinstance(node, Backref):
            return c.wrap(f" #{node.index}", c.yellow)
        if isinstance(node, NamedBackref):
            return c.wrap(f' "{node.name}"', c.yellow)
        if isinstance(node, SubroutineRef):
            if node.name is not None:
                return c.wrap(f" {node.kind.name} '{node.name}'", c.yellow)
            if node.n is not None:
                return c.wrap(f" {node.kind.name} {node.n}", c.yellow)
            return c.wrap(f" {node.kind.name}", c.yellow)
        if isinstance(node, InlineOptions):
            setf = ",".join(sorted([f.name for f in node.set_flags]))
            unsetf = ",".join(sorted([f.name for f in node.unset_flags]))
            return c.wrap(f" (+{setf} -{unsetf})", c.dim)
        if isinstance(node, Conditional):
            return ""
        if isinstance(node, Quantifier):
            return c.wrap(" " + format_quantifier(node), c.magenta)
        if isinstance(node, Dot):
            return c.wrap(" .", c.yellow)
        if isinstance(node, ResetStartMatch):
            return c.wrap(" \\K", c.yellow)
        if isinstance(node, OneDataUnit):
            return c.wrap(" \\C", c.yellow)
        if isinstance(node, ExtendedUnicodeChar):
            return c.wrap(" \\X", c.yellow)
        if isinstance(node, Callout):
            return c.wrap(f" (?C{node.number if node.number is not None else ''})", c.yellow)
        if isinstance(node, UnresolvedNumericEscape):
            return c.wrap(f" unresolved \\{node.digits}", c.yellow)
        return ""

    def walk(node, prefix: str = "", is_last: bool = True, depth: int = 0) -> None:
        if max_depth is not None and depth > max_depth:
            return
        conn = "└─ " if is_last else "├─ "
        label = f"{node_label(node)}{el_details(node)}{fmt_span(node)}"
        add_line(prefix, conn, label)
        child_prefix = prefix + ("   " if is_last else "│  ")

        # enumerate children by node type
        if isinstance(node, Regex):
            walk(node.alternation, child_prefix, True, depth + 1)
        elif isinstance(node, Alternation):
            for i, seq in enumerate(node.branches):
                ilast = i == len(node.branches) - 1
                add_line(child_prefix, "├─ " if not ilast else "└─ ", c.wrap(f"Branch {i+1}", c.blue))
                walk(seq, child_prefix + ("│  " if not ilast else "   "), True, depth + 1)
        elif hasattr(node, "elements") and not isinstance(node, CharacterClass):
            elems = node.elements  # Sequence
            for i, el in enumerate(elems):
                walk(el, child_prefix, i == len(elems) - 1, depth + 1)
        elif isinstance(node, Quantified):
            walk(node.atom, child_prefix, True, depth + 1)
        elif isinstance(node, Group):
            walk(node.content, child_prefix, True, depth + 1)
        elif isinstance(node, LookAround):
            walk(node.content, child_prefix, True, depth + 1)
        elif isinstance(node, Conditional):
            add_line(child_prefix, "├─ ", c.wrap("Condition", c.blue))
            # condition details are carried as a separate node in our model; it's fine to omit deep details here
            add_line(child_prefix, "├─ ", c.wrap("Yes", c.blue))
            walk(node.yes, child_prefix + "│  ", True if node.no is None else False, depth + 1)
            if node.no is not None:
                add_line(child_prefix, "└─ ", c.wrap("No", c.blue))
                walk(node.no, child_prefix + "   ", True, depth + 1)
        elif isinstance(node, CharacterClass):
            for i, it in enumerate(node.items):
                ilast = i == len(node.items) - 1
                label = ""
                info = ""
                if isinstance(it, CharacterClassRange):
                    s = it.start.value if hasattr(it.start, 'value') else ''
                    e = it.end.value if hasattr(it.end, 'value') else ''
                    label = "Range"
                    info = f" '{s}'-'{e}'"
                elif isinstance(it, Literal):
                    t = _text_for(it) or it.value
                    label = "Literal"
                    info = f" '{t}'"
                elif isinstance(it, PosixCharacterClass):
                    label = "PosixCharacterClass"
                    info = f" {'^' if it.negated else ''}{it.name}"
                elif isinstance(it, ClassShorthandNode):
                    label = "ClassShorthandNode"
                    n = it.shorthand.value
                    extra = f"{{{it.property_name}}}" if it.property_name else ""
                    info = f" \"{n}\"{extra}"
                else:
                    label = it.__class__.__name__
                colored = c.wrap(label, c.cyan) + c.wrap(info, c.yellow)
                add_line(child_prefix, "└─ " if ilast else "├─ ", colored)

    walk(ast)
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pcre", description="PCRE parser debug/pretty-printer")
    g = p.add_mutually_exclusive_group(required=False)
    g.add_argument("pattern", nargs="?", help="PCRE pattern string. If omitted, read from STDIN.")
    g.add_argument("-f", "--file", dest="file", help="Read pattern from file path")
    p.add_argument("-j", "--json", action="store_true", help="Output JSON AST instead of tree")
    p.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
    p.add_argument("--show-spans", action="store_true", help="Show source spans for nodes")
    p.add_argument("--max-depth", type=int, default=None, help="Limit printed tree depth")
    p.add_argument("-m", "--minimal", action="store_true", help="Minimal pretty print: rule + associated text only")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(argv)

    if args.file:
        try:
            with open(args.file, "r", encoding="utf-8") as fh:
                pattern = fh.read().strip()
        except OSError as e:
            print(f"Error reading file: {e}", file=sys.stderr)
            return 2
    elif args.pattern is None:
        pattern = sys.stdin.read().strip()
    else:
        pattern = args.pattern

    try:
        ast = parse_regex(pattern, options=ParserOptions(collapse_alternation=args.minimal))
    except PCREError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    if args.json:
        obj = to_serializable(ast)
        print(json.dumps(obj, indent=2, ensure_ascii=False))
        return 0

    use_color = (not args.no_color) and supports_color(sys.stdout)
    print(
        pp(
            ast,
            use_color=use_color,
            show_spans=args.show_spans,
            max_depth=args.max_depth,
            minimal=args.minimal,
            source_text=pattern,
        )
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())


