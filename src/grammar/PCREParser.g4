parser grammar PCREParser;

options { tokenVocab=PCRELexer; }

// Most single line comments above the lexer- and  parser rules
// are copied from the official PCRE man pages (last updated:
// 10 January 2012): http://www.pcre.org/pcre.txt

// START-OF-PATTERN OPTIONS (PCRE2)
//
// These special items may appear only at the start of a pattern.
// They affect the entire pattern matching process.
regex
 : start_option* alternation EOF
 ;

start_option
 : newline_convention
 | bsr_option
 | utf_option
 | ucp_option
 | optimization_option
 | limit_option
 ;

// NEWLINE CONVENTIONS
//
//         (*CR)           carriage return only
//         (*LF)           linefeed only
//         (*CRLF)         carriage return followed by linefeed
//         (*ANYCRLF)      any of the three above
//         (*ANY)          all Unicode newline sequences
//         (*NUL)          the NUL character (binary zero)
newline_convention
 : OpenParen Star CUC RUC CloseParen                                           // (*CR)
 | OpenParen Star LUC FUC CloseParen                                           // (*LF)
 | OpenParen Star CUC RUC LUC FUC CloseParen                                   // (*CRLF)
 | OpenParen Star AUC NUC YUC CUC RUC LUC FUC CloseParen                       // (*ANYCRLF)
 | OpenParen Star AUC NUC YUC CloseParen                                       // (*ANY)
 | OpenParen Star NUC UUC LUC CloseParen                                       // (*NUL)
 ;

// BACKSLASH-R CONVENTIONS
//
//         (*BSR_ANYCRLF)  CR, LF, or CRLF
//         (*BSR_UNICODE)  any Unicode newline sequence
bsr_option
 : OpenParen Star BUC SUC RUC Underscore AUC NUC YUC CUC RUC LUC FUC CloseParen     // (*BSR_ANYCRLF)
 | OpenParen Star BUC SUC RUC Underscore UUC NUC IUC CUC OUC DUC EUC CloseParen     // (*BSR_UNICODE)
 ;

// UTF AND UCP OPTIONS
//
//         (*UTF)          pattern and subject are UTF strings
//         (*UTF8)         same as (*UTF) for 8-bit library
//         (*UTF16)        same as (*UTF) for 16-bit library
//         (*UTF32)        same as (*UTF) for 32-bit library
//         (*UCP)          use Unicode properties for \d, \w, etc.
utf_option
 : OpenParen Star UUC TUC FUC CloseParen                                       // (*UTF)
 | OpenParen Star UUC TUC FUC D8 CloseParen                                    // (*UTF8)
 | OpenParen Star UUC TUC FUC D1 D6 CloseParen                                 // (*UTF16)
 | OpenParen Star UUC TUC FUC D3 D2 CloseParen                                 // (*UTF32)
 ;

ucp_option
 : OpenParen Star UUC CUC PUC CloseParen                                       // (*UCP)
 ;

// OPTIMIZATION OPTIONS
//
//         (*NO_START_OPT)      disable start-up optimizations
//         (*NO_AUTO_POSSESS)   disable auto-possessification
optimization_option
 : OpenParen Star NUC OUC Underscore SUC TUC AUC RUC TUC Underscore OUC PUC TUC CloseParen           // (*NO_START_OPT)
 | OpenParen Star NUC OUC Underscore AUC UUC TUC OUC Underscore PUC OUC SUC SUC EUC SUC SUC CloseParen  // (*NO_AUTO_POSSESS)
 ;

// LIMIT OPTIONS
//
//         (*LIMIT_HEAP=n)      set heap limit
//         (*LIMIT_MATCH=n)     set match limit
//         (*LIMIT_DEPTH=n)     set depth limit
limit_option
 : OpenParen Star LUC IUC MUC IUC TUC Underscore HUC EUC AUC PUC Equals number CloseParen            // (*LIMIT_HEAP=n)
 | OpenParen Star LUC IUC MUC IUC TUC Underscore MUC AUC TUC CUC HUC Equals number CloseParen        // (*LIMIT_MATCH=n)
 | OpenParen Star LUC IUC MUC IUC TUC Underscore DUC EUC PUC TUC HUC Equals number CloseParen        // (*LIMIT_DEPTH=n)
 ;

// ALTERNATION
//
//         expr|expr|expr...
alternation
 : expr (Pipe expr)*
 ;

expr
 : element*
 ;

element
 : quantifiable_atom quantifier?
 | nonquantifiable_atom
 ;

// QUANTIFIERS
//
//         ?           0 or 1, greedy
//         ?+          0 or 1, possessive
//         ??          0 or 1, lazy
//         *           0 or more, greedy
//         *+          0 or more, possessive
//         *?          0 or more, lazy
//         +           1 or more, greedy
//         ++          1 or more, possessive
//         +?          1 or more, lazy
//         {n}         exactly n
//         {n,m}       at least n, no more than m, greedy
//         {n,m}+      at least n, no more than m, possessive
//         {n,m}?      at least n, no more than m, lazy
//         {n,}        n or more, greedy
//         {n,}+       n or more, possessive
//         {n,}?       n or more, lazy
quantifier
 : QuestionMark quantifier_type
 | Plus quantifier_type
 | Star quantifier_type
 | OpenBrace number CloseBrace quantifier_type
 | OpenBrace number Comma CloseBrace quantifier_type
 | OpenBrace number Comma number CloseBrace quantifier_type
 ;

quantifier_type
 : Plus
 | QuestionMark
 | /* nothing */
 ;

// CHARACTER CLASSES
//
//         [...]       positive character class
//         [^...]      negative character class
//         [x-y]       range (can be used for hex characters)
//         [[:xxx:]]   positive POSIX named set
//         [[:^xxx:]]  negative POSIX named set
//
//         alnum       alphanumeric
//         alpha       alphabetic
//         ascii       0-127
//         blank       space or tab
//         cntrl       control character
//         digit       decimal digit
//         graph       printing, excluding space
//         lower       lower case letter
//         print       printing, including space
//         punct       printing, excluding alphanumeric
//         space       white space
//         upper       upper case letter
//         word        same as \w
//         xdigit      hexadecimal digit
//
//       In PCRE, POSIX character set names recognize only ASCII  characters  by
//       default,  but  some  of them use Unicode properties if PCRE_UCP is set.
//       You can use \Q...\E inside a character class.
character_class
 : CharacterClassStart Caret? first_cc_item cc_tail CharacterClassEnd     // at least one item
 ;

first_cc_item
 : CharacterClassEnd                      // ']' literal allowed only first
 | Hyphen                                 // '-' literal allowed only first
 | cc_item                                // normal item or range
 ;

cc_tail
 : (cc_item)* Hyphen?                     // allow trailing '-' literal
 ;

cc_item
 : cc_range
 | cc_atom                                // a single atom (no range)
 ;

cc_range
 : cc_literal Hyphen cc_literal
 ;

// BACKREFERENCES
//
//         \n              reference by number (can be ambiguous)
//         \gn             reference by number
//         \g{n}           reference by number
//         \g{-n}          relative reference by number
//         \k<name>        reference by name (Perl)
//         \k'name'        reference by name (Perl)
//         \g{name}        reference by name (Perl)
//         \k{name}        reference by name (.NET)
//         (?P=name)       reference by name (Python)
backreference
 : numeric_ambiguous // \1..\999
 | SubroutineOrBackrefStartG number
 | SubroutineOrBackrefStartG OpenBrace number CloseBrace
 | SubroutineOrBackrefStartG OpenBrace Hyphen number CloseBrace
 | NamedReferenceStartK LessThan name GreaterThan
 | NamedReferenceStartK SingleQuote name SingleQuote
 | SubroutineOrBackrefStartG OpenBrace name CloseBrace
 | NamedReferenceStartK OpenBrace name CloseBrace
 | OpenParen QuestionMark PUC Equals name CloseParen
 ;

numeric_ambiguous
 : Backslash (D1 | D2 | D3 | D4 | D5 | D6 | D7 | D8 | D9) digits?
 ;

// CAPTURING
//
//         (...)           capturing group
//         (?<name>...)    named capturing group (Perl)
//         (?'name'...)    named capturing group (Perl)
//         (?P<name>...)   named capturing group (Python)
//         (?:...)         non-capturing group
//         (?|...)         non-capturing group; reset group numbers for
//                          capturing groups in each alternative
//
// ATOMIC GROUPS
//
//         (?>...)         atomic, non-capturing group
capture
 : OpenParen QuestionMark LessThan name GreaterThan alternation CloseParen
 | OpenParen QuestionMark SingleQuote name SingleQuote alternation CloseParen
 | OpenParen QuestionMark PUC LessThan name GreaterThan alternation CloseParen
 | OpenParen alternation CloseParen
 ;

non_capture
 : OpenParen QuestionMark Colon alternation CloseParen
 | OpenParen QuestionMark Pipe alternation CloseParen
 | OpenParen QuestionMark GreaterThan alternation CloseParen
 | OpenParen QuestionMark option_flags Colon alternation CloseParen
 ;

// COMMENT
//
//         (?#....)        comment (not nestable)
comment
 : Comment
 ;

// OPTION SETTING
//
//         (?i)            caseless
//         (?J)            allow duplicate names
//         (?m)            multiline
//         (?s)            single line (dotall)
//         (?U)            default ungreedy (lazy)
//         (?x)            extended (ignore white space)
//         (?-...)         unset option(s)
option
 : OpenParen QuestionMark option_flags Hyphen option_flags CloseParen
 | OpenParen QuestionMark option_flags CloseParen
 | OpenParen QuestionMark Hyphen option_flags CloseParen
 ;

option_flags
 : option_flag+
 ;

option_flag
 : ILC
 | JUC
 | MLC
 | SLC
 | UUC
 | XLC
 ;

// LOOKAHEAD AND LOOKBEHIND ASSERTIONS
//
//         (?=...)         positive look ahead
//         (?!...)         negative look ahead
//         (?<=...)        positive look behind
//         (?<!...)        negative look behind
//
//       Each top-level branch of a look behind must be of a fixed length.
look_around
 : OpenParen QuestionMark Equals alternation CloseParen
 | OpenParen QuestionMark Exclamation alternation CloseParen
 | OpenParen QuestionMark LessThan Equals alternation CloseParen
 | OpenParen QuestionMark LessThan Exclamation alternation CloseParen
 ;

// SUBROUTINE REFERENCES (POSSIBLY RECURSIVE)
//
//         (?R)            recurse whole pattern
//         (?n)            call subpattern by absolute number
//         (?+n)           call subpattern by relative number
//         (?-n)           call subpattern by relative number
//         (?&name)        call subpattern by name (Perl)
//         (?P>name)       call subpattern by name (Python)
//         \g<name>        call subpattern by name (Oniguruma)
//         \g'name'        call subpattern by name (Oniguruma)
//         \g<n>           call subpattern by absolute number (Oniguruma)
//         \g'n'           call subpattern by absolute number (Oniguruma)
//         \g<+n>          call subpattern by relative number (PCRE extension)
//         \g'+n'          call subpattern by relative number (PCRE extension)
//         \g<-n>          call subpattern by relative number (PCRE extension)
//         \g'-n'          call subpattern by relative number (PCRE extension)
subroutine_reference
 : OpenParen QuestionMark RUC CloseParen
 | OpenParen QuestionMark number CloseParen
 | OpenParen QuestionMark Plus number CloseParen
 | OpenParen QuestionMark Hyphen number CloseParen
 | OpenParen QuestionMark Ampersand name CloseParen
 | OpenParen QuestionMark PUC GreaterThan name CloseParen
 | SubroutineOrBackrefStartG LessThan name GreaterThan
 | SubroutineOrBackrefStartG SingleQuote name SingleQuote
 | SubroutineOrBackrefStartG LessThan number GreaterThan
 | SubroutineOrBackrefStartG SingleQuote number SingleQuote
 | SubroutineOrBackrefStartG LessThan Plus number GreaterThan
 | SubroutineOrBackrefStartG SingleQuote Plus number SingleQuote
 | SubroutineOrBackrefStartG LessThan Hyphen number GreaterThan
 | SubroutineOrBackrefStartG SingleQuote Hyphen number SingleQuote
 ;

// CONDITIONAL PATTERNS
//
//         (?(condition)yes-pattern)
//         (?(condition)yes-pattern|no-pattern)
//
//         (?(n)...        absolute reference condition
//         (?(+n)...       relative reference condition
//         (?(-n)...       relative reference condition
//         (?(<name>)...   named reference condition (Perl)
//         (?('name')...   named reference condition (Perl)
//         (?(name)...     named reference condition (PCRE)
//         (?(R)...        overall recursion condition
//         (?(Rn)...       specific group recursion condition
//         (?(R&name)...   specific recursion condition
//         (?(DEFINE)...   define subpattern for reference
//         (?(assert)...   assertion condition
conditional
 : OpenParen QuestionMark OpenParen number CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen Plus number CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen Hyphen number CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen LessThan name GreaterThan CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen SingleQuote name SingleQuote CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen RUC number CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen RUC CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen RUC Ampersand name CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen DUC EUC FUC IUC NUC EUC CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen ALC SLC SLC ELC RLC TLC CloseParen alternation (Pipe alternation)? CloseParen
 | OpenParen QuestionMark OpenParen name CloseParen alternation (Pipe alternation)? CloseParen
 ;

// BACKTRACKING CONTROL
//
//       The following act immediately they are reached:
//
//         (*ACCEPT)       force successful match
//         (*FAIL)         force backtrack; synonym (*F)
//         (*MARK:NAME)    set name to be passed back; synonym (*:NAME)
//
//       The  following  act only when a subsequent match failure causes a back-
//       track to reach them. They all force a match failure, but they differ in
//       what happens afterwards. Those that advance the start-of-match point do
//       so only if the pattern is not anchored.
//
//         (*COMMIT)       overall failure, no advance of starting point
//         (*PRUNE)        advance to next starting character
//         (*PRUNE:NAME)   equivalent to (*MARK:NAME)(*PRUNE)
//         (*SKIP)         advance to current matching position
//         (*SKIP:NAME)    advance to position corresponding to an earlier
//                         (*MARK:NAME); if not found, the (*SKIP) is ignored
//         (*THEN)         local failure, backtrack to next alternation
//         (*THEN:NAME)    equivalent to (*MARK:NAME)(*THEN)
backtrack_control
 : OpenParen Star AUC CUC CUC EUC PUC TUC CloseParen
 | OpenParen Star FUC (AUC IUC LUC)? CloseParen
 | OpenParen Star (MUC AUC RUC KUC)? Colon name CloseParen
 | OpenParen Star CUC OUC MUC MUC IUC TUC CloseParen
 | OpenParen Star PUC RUC UUC NUC EUC CloseParen
 | OpenParen Star PUC RUC UUC NUC EUC Colon name CloseParen
 | OpenParen Star SUC KUC IUC PUC CloseParen
 | OpenParen Star SUC KUC IUC PUC Colon name CloseParen
 | OpenParen Star TUC HUC EUC NUC CloseParen
 | OpenParen Star TUC HUC EUC NUC Colon name CloseParen
 ;

// CALLOUTS
//
//         (?C)         callout
//         (?Cn)        callout with data n
//         (?C'name')   callout with string argument (single quotes)
//         (?C"name")   callout with string argument (double quotes)
callout
 : OpenParen QuestionMark CUC CloseParen
 | OpenParen QuestionMark CUC number CloseParen
 | NamedCalloutSingle
 | NamedCalloutDouble
 ;

atom
 : quantifiable_atom
 | nonquantifiable_atom
 ;

 quantifiable_atom
 : subroutine_reference        // (?&name), (?1), etc.
 | shared_atom                 // \d \w \s ... all text-producing
 | literal
 | character_class
 | capture
 | non_capture                 // (?:...), (?|...) – consume text
 | backreference               // \1, \k<name>, etc.
 | conditional                 // (?(cond)yes|no)
 | script_run                  // (*sr:...), (*asr:...) – PCRE2 script runs
 | Dot                         // '.'
 ;

// SCRIPT RUNS (PCRE2)
//
//         (*script_run:...)         successful match requires all chars in same script
//         (*sr:...)                 short form of (*script_run:...)
//         (*atomic_script_run:...)  atomic version of script run
//         (*asr:...)                short form of (*atomic_script_run:...)
script_run
 : OpenParen Star SLC RLC Colon alternation CloseParen                                                           // (*sr:...)
 | OpenParen Star SLC CLC RLC ILC PLC TLC Underscore RLC ULC NLC Colon alternation CloseParen                    // (*script_run:...)
 | OpenParen Star ALC SLC RLC Colon alternation CloseParen                                                       // (*asr:...)
 | OpenParen Star ALC TLC OLC MLC ILC CLC Underscore SLC CLC RLC ILC PLC TLC Underscore RLC ULC NLC Colon alternation CloseParen  // (*atomic_script_run:...)
 ;

nonquantifiable_atom
 : comment                   // (?#...)
 | option                    // (?i) etc. are zero-width setting toggles
 | look_around               // (?=...), (?!...), (?<=...), (?<!...)
 | backtrack_control         // (*ACCEPT), (*THEN), (*PRUNE), ...
 | callout                   // (?C) is zero-width
 | Caret                     // ^    anchors/zero-width
 | StartOfSubject            // \A
 | WordBoundary              // \b
 | NonWordBoundary           // \B
 | EndOfSubjectOrLine        // $
 | EndOfSubjectOrLineEndOfSubject // \Z
 | EndOfSubject              // \z
 | PreviousMatchInSubject    // \G
 | ResetStartMatch           // \K
 | OneDataUnit               // \C – acts like one data unit; if you want to allow quantifiers, move it to quantifiable_atom
 | ExtendedUnicodeChar       // \X – produces a sequence; typically quantifiable; move if desired
 ;
// MISSING: newline_convention
// OneDataUnit and ExtendedUnicodeChar are quantifiable


cc_atom
 : cc_range
 | shared_atom
 | cc_literal
 | POSIXNamedSet
 | POSIXNegatedNamedSet
 ;

shared_atom
 : ControlChar
 | DecimalDigit
 | NotDecimalDigit
 | HorizontalWhiteSpace
 | NotHorizontalWhiteSpace
 | NotNewLine
 | CharWithProperty
 | CharWithoutProperty
 | NewLineSequence
 | WhiteSpace
 | NotWhiteSpace
 | VerticalWhiteSpace
 | NotVerticalWhiteSpace
 | WordChar
 | NotWordChar
 ;

literal
 : shared_literal
 | RBracketLiteral
 ;

cc_literal
 : shared_literal
 | Dot
 | CharacterClassStart
 | Caret
 | QuestionMark
 | Plus
 | Star
 | WordBoundary
 | EndOfSubjectOrLine
 | Pipe
 | OpenParen
 | CloseParen
 | NumericAmbiguousCC // \1, \12... inside CC -> always octal in semantics
 | OctalCharStrict0CC // \0, \07, \077 inside CC
 ;

shared_literal
 : octal_char_strict0
 | letter
 | digit
 | BellChar
 | EscapeChar
 | FormFeed
 | NewLine
 | CarriageReturn
 | Tab
 | HexChar
 | OctalBraceEscape
 | Quoted
 | OpenBrace
 | CloseBrace
 | Comma
 | Hyphen
 | LessThan
 | GreaterThan
 | SingleQuote
 | Underscore
 | Colon
 | Hash
 | Equals
 | Exclamation
 | Ampersand
 | OtherChar
 ;
 // MISSING: BlockQuoted right below Quoted

 octal_char_strict0
 : Backslash D0 octal_digit (octal_digit)?
 ;

number
 : digits
 ;

octal_char
 : Backslash octal_digit (octal_digit (octal_digit)?)?
 ;

octal_digit
 : D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7
 ;

digits
 : digit+
 ;

digit
 : D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7 | D8 | D9
 ;

name
 : alpha_nums
 ;

alpha_nums
 : (letter | Underscore) (letter | Underscore | digit)*
 ;

letter
 : ALC | BLC | CLC | DLC | ELC | FLC | GLC | HLC | ILC | JLC | KLC | LLC | MLC | NLC | OLC | PLC | QLC | RLC | SLC | TLC | ULC | VLC | WLC | XLC | YLC | ZLC |
   AUC | BUC | CUC | DUC | EUC | FUC | GUC | HUC | IUC | JUC | KUC | LUC | MUC | NUC | OUC | PUC | QUC | RUC | SUC | TUC | UUC | VUC | WUC | XUC | YUC | ZUC
 ;
