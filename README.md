# YAPP: Yet Another PCRE Parser

CLI usage:

```
python -m pcre.cli '(?<name>a)|\1'
```

Options:
- `-j/--json`: print JSON AST
- `--no-color`: disable colors
- `--show-spans`: show source spans
- `--max-depth N`: limit printed depth

## To-do list
- [ ] In PCRE character class ranges shorthand escape sequences (\\h, \\H, \\s, \\S, \\v, \\V, \\w, \\W, \\d, \\D) can be placed on left hand side of the range, but this time it is not a range anymore semantically. However, it cannot appear in the right hand side of the range, it should be an error. Fix this behavior in ANTLR grammar.
- [ ] Utilize PosixCharacterClassKind enum when parsing POSIX character classes
- [ ] Simplify character class logic and lexer altogether in ANTLR grammar and do the validation in semantic passes
- [ ] Simplify numeric_ambiguous logic in ANTLR grammar, if possible
- [ ] Add support for (*NO_START_OPT) (*UTF8) (*UTF16) (*UCP) options in ANTLR grammar
- [ ] Add support for newline conventions in ANTLR grammar ( (*CR) (*LF) (*CRLF) (*ANYCRLF) (*ANY) (*BSR_ANYCRLF) (*BSR_UNICODE) )
- [ ] When processing quoted literals set type to QUOTED
- [ ] One data unit (\C) and extended unicode character (\X) are quantifiable, move them to quantifiable_atom with the correct semantics
