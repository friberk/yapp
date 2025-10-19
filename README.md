# YAPP: Yet Another PCRE Parser

YAPP is a Python library for parsing Perl-Compatible Regular Expressions (PCRE)
into a semantic Abstract Syntax Tree (AST). It uses ANTLR grammars for syntax,
then applies semantic passes to resolve capture numbering, references, inline
options, and character-class details. The project also ships a CLI for quick
inspection of patterns.

## Table of Contents

- [Features](#features)
- [Installation](#installation)
- [Quickstart](#quickstart)
- [Command Line Interface](#command-line-interface)
- [Library API](#library-api)
- [AST Serialization](#ast-serialization)
- [Semantic Pipeline](#semantic-pipeline)
- [Errors and Validation](#errors-and-validation)
- [Project Layout](#project-layout)
- [Development Workflow](#development-workflow)
- [Release Checklist](#release-checklist)
- [License](#license)

## Features

- Full PCRE grammar backed by ANTLR v4.
- Semantic passes that resolve tricky PCRE rules (branch-reset groups,
  conditional references, lookbehind width checks, etc.).
- Uniform AST dataclasses with source spans for every node.
- Round-trip support: build a regex string from an AST via
  `yapp.ast.serialize.regex_to_pattern`.
- CLI with colour output, JSON emission, and depth limiting.
- Purpose-built error types (`UnknownGroupNumber`, `InvalidHexEscape`, …) for
  downstream consumers.

## Installation

Install directly from PyPI:

```bash
python -m pip install yapp
```

For local development, clone the repository and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Quickstart

Parse a pattern and inspect the resulting AST:

```python
from yapp import ParserOptions, parse_pattern

result = parse_pattern(r"([a-z]+)\1")
ast = result.ast

# Collapse single-branch alternations to simplify the tree.
options = ParserOptions(collapse_alternation=True)
ast_minimal = parse_pattern(r"(?:foo)", options=options).ast
```

Prefer the reusable `RegexParser` when parsing multiple patterns with the same configuration:

```python
from yapp import ParserOptions, RegexParser

parser = RegexParser(ParserOptions(collapse_alternation=True))
ast = parser.parse(r"(?<word>[a-z]+)").ast
print(ast)
```

## Command Line Interface

The CLI offers a fast way to visualise ASTs:

```bash
python -m yapp.cli "([a-z]+)\1"
```

Common options:

- `-j`, `--json` – emit JSON instead of a tree.
- `-m`, `--minimal` – collapse trivial wrappers for a compact view.
- `--max-depth N` – truncate the tree after *N* levels.
- `--no-color` – disable ANSI colours (useful for logs).
- `--is-k` – print whether the pattern adheres to Kleene's regular-expression grammar.

See `python -m yapp.cli --help` for more options.

## Library API

The public API lives under `yapp.parser` (mirrored at `yapp.parse` for backwards compatibility).

- `parse_pattern(pattern, *, options=None)` returns a :class:`ParseResult` containing the AST.
- `parse_regex(pattern, options=None)` is a convenience wrapper returning just the :class:`Regex` AST.
- `RegexParser(options=None)` lets you keep a configured parser instance and call :meth:`RegexParser.parse` repeatedly.
- `ParserOptions` configures the semantic pipeline (collapsing alternations or adding extra passes).
- `is_k_regex(pattern)` returns ``True`` when the pattern only uses Kleene-algebra constructs.

All AST nodes are defined in `yapp.ast.nodes` as dataclasses. Each node contains
a `span` so you can map AST elements back to the original source.

## AST Serialization

Convert an AST into a JSON-friendly payload:

```python
from yapp.ast.serialize import to_serializable

payload = to_serializable(ast)
```

Reconstruct a canonical PCRE string from a semantic AST:

```python
from yapp.ast.serialize import regex_to_pattern

pattern = regex_to_pattern(ast)
assert pattern == r"([a-z]+)\1"
```

## AST Traversal

Traverse or transform ASTs with the `yapp.ast.traverse` helpers:

```python
from yapp.ast.traverse import NodeVisitor, NodeTransformer

class LiteralCollector(NodeVisitor):
    def __init__(self):
        self.values = []

    def visit_Literal(self, node):
        self.values.append(node.value)
        return super().generic_visit(node)

class CommentRemover(NodeTransformer):
    def visit_Comment(self, node):
        return None
```

The visitor recursively walks child nodes, while the transformer lets you
rewrite nodes in place or remove them by returning `None`. All traversal helpers
understand the semantic tree produced after the parser's normalisation passes.

## Semantic Pipeline

`parse_regex` executes the following passes:

1. **ASTBuilder** – constructs the initial tree from ANTLR tokens.
2. **number_captures** – assigns capture indices, handling branch-reset groups.
3. **resolve_references** – resolves numeric and named back-references.
4. **validate_conditionals** – checks conditional patterns for valid groups.
5. **propagate_options** – applies inline flags to the correct scopes.
6. **normalize_character_classes** – removes grammar artefacts and normalises
   character-class items.
7. **Quantifier and range validation** – enforces ordering and stack rules.
8. **compute_width** – runs width analysis (e.g., for lookbehind validation).
9. **Alternation collapse** (optional) – applied when `ParserOptions` requests
   it.

Understanding this pipeline helps when extending the parser or integrating the
output into other tooling.

## Errors and Validation

Semantic errors are defined in `yapp.errors`. Notable exceptions:

- `UnknownGroupNumber`
- `UnknownGroupName`
- `InvalidHexEscape`
- `VariableLengthLookbehind`
- `DuplicateGroupName`

Catch these exceptions to present user-friendly messages or to block invalid
patterns from reaching production systems.

## Project Layout

``src/yapp/``  
Library source code.

``src/yapp/ast/nodes.py``  
AST dataclasses, enums, and type aliases.

``src/yapp/ast/serialize.py``  
Serialization helpers (`to_serializable`, `regex_to_pattern`).

``src/yapp/parser/``  
High-level parsing API (`RegexParser`, helpers, diagnostics).

``src/yapp/core/``  
AST builder, semantic pipeline, and individual passes.

``src/yapp/cli/``  
Command-line interface and pretty-print utilities.

``src/yapp/parse.py``  
Compatibility facade targeting the new parser package.

``src/grammar/``  
ANTLR grammars and generated lexer/parser outputs.

``tests/``  
Pytest suite covering syntax, semantics, and utility helpers.

## Development Workflow

1. Create and activate a virtual environment, then install requirements.
2. Implement changes with focused tests (the suite prefers small, targeted cases).
3. Run the tests:

   ```bash
   source .venv/bin/activate
   pytest -q
   ```

4. If you modify the grammar, regenerate the ANTLR targets before committing.

## To-do list
- [ ] In PCRE character class ranges shorthand escape sequences (\\h, \\H, \\s, \\S, \\v, \\V, \\w, \\W, \\d, \\D) can be placed on left hand side of the range, but this time it is not a range anymore semantically. However, it cannot appear in the right hand side of the range, it should be an error. Fix this behavior in ANTLR grammar.
- [ ] Utilize PosixCharacterClassKind enum when parsing POSIX character classes
- [ ] Simplify character class logic and lexer altogether in ANTLR grammar and do the validation in semantic passes
- [ ] Simplify numeric_ambiguous logic in ANTLR grammar, if possible
- [ ] Add support for (*NO_START_OPT) (*UTF8) (*UTF16) (*UCP) options in ANTLR grammar
- [ ] Add support for newline conventions in ANTLR grammar ( (*CR) (*LF) (*CRLF) (*ANYCRLF) (*ANY) (*BSR_ANYCRLF) (*BSR_UNICODE) )
- [ ] When processing quoted literals set type to QUOTED
- [ ] One data unit (\C) and extended unicode character (\X) are quantifiable, move them to quantifiable_atom with the correct semantics

## Release Checklist

- Ensure `pytest -q` passes on a clean working tree.
- Update dependency pins if necessary.
- Bump the package version in your packaging metadata.
- Build the distribution and verify it:

  ```bash
  python -m build
  twine check dist/*
  ```

- Publish to PyPI (or Test PyPI first):

  ```bash
  twine upload dist/*
  ```

## License

No explicit licence is provided yet. Add one before publishing to PyPI so
downstream users know the terms of use.
