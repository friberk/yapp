"""Command-line interface for the YAPP parser."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from ..errors import PCREError
from ..parser import ParserOptions, parse_pattern
from .printer import render_tree, supports_color


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yapp",
        description="Inspect PCRE patterns by producing semantic ASTs.",
    )
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument("pattern", nargs="?", help="PCRE pattern string. If omitted, read from STDIN.")
    source.add_argument("-f", "--file", dest="file", help="Read pattern from the given file path.")
    parser.add_argument(
        "-j",
        "--json",
        action="store_true",
        help="Output JSON AST instead of the tree representation.",
    )
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI colours.")
    parser.add_argument("--show-spans", action="store_true", help="Display node spans alongside labels.")
    parser.add_argument("--max-depth", type=int, default=None, help="Limit the printed tree depth.")
    parser.add_argument(
        "-m",
        "--minimal",
        action="store_true",
        help="Render compact tree where node labels include source excerpts.",
    )
    parser.add_argument(
        "--collapse-alternation",
        action="store_true",
        help="Collapse single-branch alternations even when not using minimal mode.",
    )
    parser.add_argument(
        "--is-k",
        action="store_true",
        help="Print whether the pattern is limited to Kleene regular expressions.",
    )
    return parser


def _load_pattern(args: argparse.Namespace) -> str:
    if args.file:
        path = Path(args.file)
        try:
            return path.read_text(encoding="utf-8").strip()
        except OSError as exc:  # pragma: no cover - exercised via CLI
            raise CLIUsageError(f"Error reading {path}: {exc}") from exc
    if args.pattern is not None:
        return args.pattern
    return sys.stdin.read().strip()


class CLIUsageError(Exception):
    """Raised when the CLI cannot continue due to invalid input."""


def run_cli(args: argparse.Namespace) -> int:
    try:
        pattern = _load_pattern(args)
    except CLIUsageError as exc:
        print(exc, file=sys.stderr)
        return 2

    options = ParserOptions(
        collapse_alternation=args.minimal or args.collapse_alternation,
    )
    try:
        result = parse_pattern(pattern, options=options)
    except PCREError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        payload = result.to_serializable()
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    use_color = (not args.no_color) and supports_color(sys.stdout)
    tree = render_tree(
        result.ast,
        use_color=use_color,
        show_spans=args.show_spans,
        max_depth=args.max_depth,
        minimal=args.minimal,
        source_text=pattern,
    )
    print(tree)

    if args.is_k:
        from ..util import is_k_regex

        print()
        print(f"K-regex: {'yes' if is_k_regex(pattern) else 'no'}")

    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_argument_parser()
    args = parser.parse_args(argv)
    return run_cli(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
