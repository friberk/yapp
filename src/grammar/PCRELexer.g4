lexer grammar PCRELexer;

// =========================
// LEXER — DEFAULT MODE
// =========================

Comment
  : '(?#' (~')')* ')'
  ;

// NAMED CALLOUTS
//
//         (?C'name')     callout with string argument (single quotes)
//         (?C"name")     callout with string argument (double quotes)
NamedCalloutSingle
  : '(?C\'' (~'\'')* '\')'
  ;

NamedCalloutDouble
  : '(?C"' (~'"')* '")'
  ;

// CHARACTERS
//
//         \a         alarm, that is, the BEL character (hex 07)
//         \cx        "control-x", where x is any ASCII character
//         \e         escape (hex 1B)
//         \f         form feed (hex 0C)
//         \n         newline (hex 0A)
//         \r         carriage return (hex 0D)
//         \t         tab (hex 09)
//         \ddd       character with octal code ddd, or backreference
//         \xhh       character with hex code hh
//         \x{hhh..}  character with hex code hhh..
BellChar       : '\\a';
ControlChar    : '\\c' ASCII;
EscapeChar     : '\\e';
FormFeed       : '\\f';
NewLine        : '\\n';
CarriageReturn : '\\r';
Tab            : '\\t';
Backslash      : '\\';
HexChar
  : '\\x'
    (
      HexDigit HexDigit?
    | '{' HexDigit HexDigit? HexDigit? HexDigit? '}'
    )?
  ;

// OCTAL ESCAPE
//
//         \o{ddd}   character with octal code ddd (PCRE2)
OctalBraceEscape
  : '\\o{' [0-7]+ '}'
  ;

// CHARACTER TYPES
//
//         .          any character except newline;
//                      in dotall mode, any character whatsoever
//         \C         one data unit, even in UTF mode (best avoided)
//         \d         a decimal digit
//         \D         a character that is not a decimal digit
//         \h         a horizontal white space character
//         \H         a character that is not a horizontal white space character
//         \N         a character that is not a newline
//         \p{xx}     a character with the xx property
//         \P{xx}     a character without the xx property
//         \R         a newline sequence
//         \s         a white space character
//         \S         a character that is not a white space character
//         \v         a vertical white space character
//         \V         a character that is not a vertical white space character
//         \w         a "word" character
//         \W         a "non-word" character
//         \X         an extended Unicode sequence
//
//       In  PCRE,  by  default, \d, \D, \s, \S, \w, and \W recognize only ASCII
//       characters, even in a UTF mode. However, this can be changed by setting
//       the PCRE_UCP option.
Dot                     : '.';
OneDataUnit             : '\\C';
DecimalDigit            : '\\d';
NotDecimalDigit         : '\\D';
HorizontalWhiteSpace    : '\\h';
NotHorizontalWhiteSpace : '\\H';
NotNewLine              : '\\N';
CharWithProperty        : '\\p{' UnderscoreAlphaNumerics '}';
CharWithoutProperty     : '\\P{' UnderscoreAlphaNumerics '}';
NewLineSequence         : '\\R';
WhiteSpace              : '\\s';
NotWhiteSpace           : '\\S';
VerticalWhiteSpace      : '\\v';
NotVerticalWhiteSpace   : '\\V';
WordChar                : '\\w';
NotWordChar             : '\\W';
ExtendedUnicodeChar     : '\\X';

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
CharacterClassStart  : '[' -> pushMode(CC_FIRST);
RBracketLiteral      : ']';

Caret                : '^';
Hyphen               : '-';
// default mode (outside CC)
POSIXNamedSet        : {False}? '[:' AlphaNumerics ':]';
POSIXNegatedNamedSet : {False}? '[:^' AlphaNumerics ':]';

QuestionMark : '?';
Plus         : '+';
Star         : '*';
OpenBrace    : '{';
CloseBrace   : '}';
Comma        : ',';

// ANCHORS AND SIMPLE ASSERTIONS
//
//         \b          word boundary
//         \B          not a word boundary
//         ^           start of subject
//                      also after internal newline in multiline mode
//         \A          start of subject
//         $           end of subject
//                      also before newline at end of subject
//                      also before internal newline in multiline mode
//         \Z          end of subject
//                      also before newline at end of subject
//         \z          end of subject
//         \G          first matching position in subject
WordBoundary                   : '\\b';
NonWordBoundary                : '\\B';
StartOfSubject                 : '\\A';
EndOfSubjectOrLine             : '$';
EndOfSubjectOrLineEndOfSubject : '\\Z';
EndOfSubject                   : '\\z';
PreviousMatchInSubject         : '\\G';

// MATCH POINT RESET
//
//         \K          reset start of match
ResetStartMatch : '\\K';

NamedReferenceStartK             : '\\k';
SubroutineOrBackrefStartG        : '\\g';

// QUOTING
//
//         \x         where x is non-alphanumeric is a literal x
//         \Q...\E    treat enclosed characters as literal
Quoted: '\\' .;
// MISSING: BlockQuoted right below Quoted

Pipe        : '|';
OpenParen   : '(';
CloseParen  : ')';
LessThan    : '<';
GreaterThan : '>';
SingleQuote : '\'';
Underscore  : '_';
Colon       : ':';
Hash        : '#';
Equals      : '=';
Exclamation : '!';
Ampersand   : '&';

ALC : 'a';
BLC : 'b';
CLC : 'c';
DLC : 'd';
ELC : 'e';
FLC : 'f';
GLC : 'g';
HLC : 'h';
ILC : 'i';
JLC : 'j';
KLC : 'k';
LLC : 'l';
MLC : 'm';
NLC : 'n';
OLC : 'o';
PLC : 'p';
QLC : 'q';
RLC : 'r';
SLC : 's';
TLC : 't';
ULC : 'u';
VLC : 'v';
WLC : 'w';
XLC : 'x';
YLC : 'y';
ZLC : 'z';

AUC : 'A';
BUC : 'B';
CUC : 'C';
DUC : 'D';
EUC : 'E';
FUC : 'F';
GUC : 'G';
HUC : 'H';
IUC : 'I';
JUC : 'J';
KUC : 'K';
LUC : 'L';
MUC : 'M';
NUC : 'N';
OUC : 'O';
PUC : 'P';
QUC : 'Q';
RUC : 'R';
SUC : 'S';
TUC : 'T';
UUC : 'U';
VUC : 'V';
WUC : 'W';
XUC : 'X';
YUC : 'Y';
ZUC : 'Z';

D1 : '1';
D2 : '2';
D3 : '3';
D4 : '4';
D5 : '5';
D6 : '6';
D7 : '7';
D8 : '8';
D9 : '9';
D0 : '0';

OtherChar : . ;

// fragments
fragment UnderscoreAlphaNumerics : (Underscore | AlphaNumeric)+;
fragment AlphaNumerics           : AlphaNumeric+;
fragment AlphaNumeric            : [a-zA-Z0-9];
fragment NonAlphaNumeric         : ~[a-zA-Z0-9];
fragment HexDigit                : [0-9a-fA-F];
fragment ASCII                   : [\u0000-\u007F];

// =========================
// LEXER — CC_FIRST MODE
// =========================

mode CC_FIRST;

// Stay here while we’re before the first item (after optional '^').
// ']' here is a literal and must NOT close the class. After the first
// real item, switch to CC mode.

CCF_Caret    : '^' -> type(Caret);                                 // still before first item
CCF_RBracket : ']' -> type(CharacterClassEnd), mode(CC);           // literal ']' as the first item (no pop)
CCF_Hyphen   : '-' -> type(Hyphen), mode(CC);                      // '-' allowed as the first item
CCF_POSIXNegatedNamedSet : ':^' AlphaNumerics ':]' -> type(POSIXNegatedNamedSet), mode(CC);
CCF_POSIXNamedSet        : ':'  AlphaNumerics ':]' -> type(POSIXNamedSet),        mode(CC);

// --- multi-char & shorthand escapes as the very first CC item ---
CCF_DecimalDigit            : '\\d' -> type(DecimalDigit),            mode(CC);
CCF_NotDecimalDigit         : '\\D' -> type(NotDecimalDigit),         mode(CC);
CCF_HorizontalWhiteSpace    : '\\h' -> type(HorizontalWhiteSpace),    mode(CC);
CCF_NotHorizontalWhiteSpace : '\\H' -> type(NotHorizontalWhiteSpace), mode(CC);
CCF_CharWithProperty        : '\\p{' UnderscoreAlphaNumerics '}' -> type(CharWithProperty),    mode(CC);
CCF_CharWithoutProperty     : '\\P{' UnderscoreAlphaNumerics '}' -> type(CharWithoutProperty), mode(CC);
CCF_NewLineSequence         : '\\R' -> type(NewLineSequence),         mode(CC);
CCF_WhiteSpace              : '\\s' -> type(WhiteSpace),              mode(CC);
CCF_NotWhiteSpace           : '\\S' -> type(NotWhiteSpace),           mode(CC);
CCF_VerticalWhiteSpace      : '\\v' -> type(VerticalWhiteSpace),      mode(CC);
CCF_NotVerticalWhiteSpace   : '\\V' -> type(NotVerticalWhiteSpace),   mode(CC);
CCF_WordChar                : '\\w' -> type(WordChar),                mode(CC);
CCF_NotWordChar             : '\\W' -> type(NotWordChar),             mode(CC);

// single-char escapes that should stay intact if they appear first
CCF_BellChar       : '\\a'       -> type(BellChar),       mode(CC);
CCF_ControlChar    : '\\c' ASCII -> type(ControlChar),    mode(CC);
CCF_EscapeChar     : '\\e'       -> type(EscapeChar),     mode(CC);
CCF_FormFeed       : '\\f'       -> type(FormFeed),       mode(CC);
CCF_NewLine        : '\\n'       -> type(NewLine),        mode(CC);
CCF_CarriageReturn : '\\r'       -> type(CarriageReturn), mode(CC);
CCF_Tab            : '\\t'       -> type(Tab),            mode(CC);

// (optional) a lone backslash as first item (kept consistent with CC mode)
CCF_Backslash      : '\\'        -> type(Backslash),      mode(CC);

// (already added previously; keep these above CCF_Other)
CCF_HexChar
  : '\\x'
    (
      HexDigit HexDigit?
    | '{' HexDigit HexDigit? HexDigit? HexDigit? '}'
    )?
    -> type(HexChar), mode(CC)
  ;
CCF_OctalBraceEscape : '\\o{' [0-7]+ '}' -> type(OctalBraceEscape), mode(CC);
CCF_Quoted   : '\\' . -> type(Quoted), mode(CC);

CCF_Other    : .   -> type(OtherChar), mode(CC);                   // any other first item, then continue in CC


// =========================
// LEXER — CC MODE
// =========================
// All rules here emit the *same* token names as default where needed,
// so parser productions work identically while in a [...] character class.

mode CC;

// Exit token
CharacterClassEnd    : ']' -> popMode; // produced only in CC mode

CC_Comment
  : '(?#' (~')')* ')' -> type(Comment)
  ;

// Tokens we need available inside CC:
CC_Caret         : '^' -> type(Caret);
CC_Hyphen        : '-' -> type(Hyphen);
CC_Dot           : '.' -> type(Dot);
CC_QuestionMark  : '?' -> type(QuestionMark);
CC_Plus          : '+' -> type(Plus);
CC_Star          : '*' -> type(Star);
CC_Pipe          : '|' -> type(Pipe);
CC_OpenParen     : '(' -> type(OpenParen);
CC_CloseParen    : ')' -> type(CloseParen);
CC_LessThan      : '<' -> type(LessThan);
CC_GreaterThan   : '>' -> type(GreaterThan);
CC_SingleQuote   : '\'' -> type(SingleQuote);
CC_Underscore    : '_' -> type(Underscore);
CC_Colon         : ':' -> type(Colon);
CC_Hash          : '#' -> type(Hash);
CC_Equals        : '=' -> type(Equals);
CC_Exclamation   : '!' -> type(Exclamation);
CC_Ampersand     : '&' -> type(Ampersand);

// POSIX named sets allowed literally inside CC
CC_POSIXNegatedNamedSet : ':^' AlphaNumerics ':]' -> type(POSIXNegatedNamedSet);
CC_POSIXNamedSet        : ':'  AlphaNumerics ':]' -> type(POSIXNamedSet);

// Escapes and shorthands valid in CC too:
CC_BellChar       : '\\a'                -> type(BellChar);
CC_ControlChar    : '\\c' ASCII          -> type(ControlChar);
CC_EscapeChar     : '\\e'                -> type(EscapeChar);
CC_FormFeed       : '\\f'                -> type(FormFeed);
CC_NewLine        : '\\n'                -> type(NewLine);
CC_CarriageReturn : '\\r'                -> type(CarriageReturn);
CC_Tab            : '\\t'                -> type(Tab);
CC_Backslash      : '\\'                 -> type(Backslash);
CC_HexChar
  : '\\x'
    (
      HexDigit HexDigit?
    | '{' HexDigit HexDigit? HexDigit? HexDigit? '}'
    )?
    -> type(HexChar)
  ;
CC_OctalBraceEscape        : '\\o{' [0-7]+ '}' -> type(OctalBraceEscape);

CC_DecimalDigit            : '\\d' -> type(DecimalDigit);
CC_NotDecimalDigit         : '\\D' -> type(NotDecimalDigit);
CC_HorizontalWhiteSpace    : '\\h' -> type(HorizontalWhiteSpace);
CC_NotHorizontalWhiteSpace : '\\H' -> type(NotHorizontalWhiteSpace);
CC_CharWithProperty        : '\\p{' UnderscoreAlphaNumerics '}' -> type(CharWithProperty);
CC_CharWithoutProperty     : '\\P{' UnderscoreAlphaNumerics '}' -> type(CharWithoutProperty);
CC_NewLineSequence         : '\\R' -> type(NewLineSequence);
CC_WhiteSpace              : '\\s' -> type(WhiteSpace);
CC_NotWhiteSpace           : '\\S' -> type(NotWhiteSpace);
CC_VerticalWhiteSpace      : '\\v' -> type(VerticalWhiteSpace);
CC_NotVerticalWhiteSpace   : '\\V' -> type(NotVerticalWhiteSpace);
CC_WordChar                : '\\w' -> type(WordChar);
CC_NotWordChar             : '\\W' -> type(NotWordChar);

CC_Quoted      : '\\' .          -> type(Quoted);

// Letters & digits (used by shared_literal etc.)
CC_ALC : 'a' -> type(ALC);
CC_BLC : 'b' -> type(BLC);
CC_CLC : 'c' -> type(CLC);
CC_DLC : 'd' -> type(DLC);
CC_ELC : 'e' -> type(ELC);
CC_FLC : 'f' -> type(FLC);
CC_GLC : 'g' -> type(GLC);
CC_HLC : 'h' -> type(HLC);
CC_ILC : 'i' -> type(ILC);
CC_JLC : 'j' -> type(JLC);
CC_KLC : 'k' -> type(KLC);
CC_LLC : 'l' -> type(LLC);
CC_MLC : 'm' -> type(MLC);
CC_NLC : 'n' -> type(NLC);
CC_OLC : 'o' -> type(OLC);
CC_PLC : 'p' -> type(PLC);
CC_QLC : 'q' -> type(QLC);
CC_RLC : 'r' -> type(RLC);
CC_SLC : 's' -> type(SLC);
CC_TLC : 't' -> type(TLC);
CC_ULC : 'u' -> type(ULC);
CC_VLC : 'v' -> type(VLC);
CC_WLC : 'w' -> type(WLC);
CC_XLC : 'x' -> type(XLC);
CC_YLC : 'y' -> type(YLC);
CC_ZLC : 'z' -> type(ZLC);

CC_AUC : 'A' -> type(AUC);
CC_BUC : 'B' -> type(BUC);
CC_CUC : 'C' -> type(CUC);
CC_DUC : 'D' -> type(DUC);
CC_EUC : 'E' -> type(EUC);
CC_FUC : 'F' -> type(FUC);
CC_GUC : 'G' -> type(GUC);
CC_HUC : 'H' -> type(HUC);
CC_IUC : 'I' -> type(IUC);
CC_JUC : 'J' -> type(JUC);
CC_KUC : 'K' -> type(KUC);
CC_LUC : 'L' -> type(LUC);
CC_MUC : 'M' -> type(MUC);
CC_NUC : 'N' -> type(NUC);
CC_OUC : 'O' -> type(OUC);
CC_PUC : 'P' -> type(PUC);
CC_QUC : 'Q' -> type(QUC);
CC_RUC : 'R' -> type(RUC);
CC_SUC : 'S' -> type(SUC);
CC_TUC : 'T' -> type(TUC);
CC_UUC : 'U' -> type(UUC);
CC_VUC : 'V' -> type(VUC);
CC_WUC : 'W' -> type(WUC);
CC_XUC : 'X' -> type(XUC);
CC_YUC : 'Y' -> type(YUC);
CC_ZUC : 'Z' -> type(ZUC);

CC_D1 : '1' -> type(D1);
CC_D2 : '2' -> type(D2);
CC_D3 : '3' -> type(D3);
CC_D4 : '4' -> type(D4);
CC_D5 : '5' -> type(D5);
CC_D6 : '6' -> type(D6);
CC_D7 : '7' -> type(D7);
CC_D8 : '8' -> type(D8);
CC_D9 : '9' -> type(D9);
CC_D0 : '0' -> type(D0);

CC_OpenBrace  : '{' -> type(OpenBrace);
CC_CloseBrace : '}' -> type(CloseBrace);
CC_Comma      : ',' -> type(Comma);

// in-CC ambiguous numeric sequence, forced to be treated as octal literal later
NumericAmbiguousCC : '\\' [1-9] [0-9]* ;

// in-CC strict \0.. octal
OctalCharStrict0CC : '\\' '0' [0-7] [0-7]? ;

CC_OtherChar : . -> type(OtherChar);
