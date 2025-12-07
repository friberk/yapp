# Generated from PCREParser.g4 by ANTLR 4.13.2
from antlr4 import *
if "." in __name__:
    from .PCREParser import PCREParser
else:
    from PCREParser import PCREParser

# This class defines a complete generic visitor for a parse tree produced by PCREParser.

class PCREParserVisitor(ParseTreeVisitor):

    # Visit a parse tree produced by PCREParser#regex.
    def visitRegex(self, ctx:PCREParser.RegexContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#start_option.
    def visitStart_option(self, ctx:PCREParser.Start_optionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#newline_convention.
    def visitNewline_convention(self, ctx:PCREParser.Newline_conventionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#bsr_option.
    def visitBsr_option(self, ctx:PCREParser.Bsr_optionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#utf_option.
    def visitUtf_option(self, ctx:PCREParser.Utf_optionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#ucp_option.
    def visitUcp_option(self, ctx:PCREParser.Ucp_optionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#optimization_option.
    def visitOptimization_option(self, ctx:PCREParser.Optimization_optionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#limit_option.
    def visitLimit_option(self, ctx:PCREParser.Limit_optionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#alternation.
    def visitAlternation(self, ctx:PCREParser.AlternationContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#expr.
    def visitExpr(self, ctx:PCREParser.ExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#element.
    def visitElement(self, ctx:PCREParser.ElementContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#quantifier.
    def visitQuantifier(self, ctx:PCREParser.QuantifierContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#quantifier_type.
    def visitQuantifier_type(self, ctx:PCREParser.Quantifier_typeContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#character_class.
    def visitCharacter_class(self, ctx:PCREParser.Character_classContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#first_cc_item.
    def visitFirst_cc_item(self, ctx:PCREParser.First_cc_itemContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#cc_tail.
    def visitCc_tail(self, ctx:PCREParser.Cc_tailContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#cc_item.
    def visitCc_item(self, ctx:PCREParser.Cc_itemContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#cc_range.
    def visitCc_range(self, ctx:PCREParser.Cc_rangeContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#backreference.
    def visitBackreference(self, ctx:PCREParser.BackreferenceContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#numeric_ambiguous.
    def visitNumeric_ambiguous(self, ctx:PCREParser.Numeric_ambiguousContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#capture.
    def visitCapture(self, ctx:PCREParser.CaptureContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#non_capture.
    def visitNon_capture(self, ctx:PCREParser.Non_captureContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#comment.
    def visitComment(self, ctx:PCREParser.CommentContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#option.
    def visitOption(self, ctx:PCREParser.OptionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#option_flags.
    def visitOption_flags(self, ctx:PCREParser.Option_flagsContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#option_flag.
    def visitOption_flag(self, ctx:PCREParser.Option_flagContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#look_around.
    def visitLook_around(self, ctx:PCREParser.Look_aroundContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#subroutine_reference.
    def visitSubroutine_reference(self, ctx:PCREParser.Subroutine_referenceContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#conditional.
    def visitConditional(self, ctx:PCREParser.ConditionalContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#backtrack_control.
    def visitBacktrack_control(self, ctx:PCREParser.Backtrack_controlContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#callout.
    def visitCallout(self, ctx:PCREParser.CalloutContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#atom.
    def visitAtom(self, ctx:PCREParser.AtomContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#quantifiable_atom.
    def visitQuantifiable_atom(self, ctx:PCREParser.Quantifiable_atomContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#script_run.
    def visitScript_run(self, ctx:PCREParser.Script_runContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#nonquantifiable_atom.
    def visitNonquantifiable_atom(self, ctx:PCREParser.Nonquantifiable_atomContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#cc_atom.
    def visitCc_atom(self, ctx:PCREParser.Cc_atomContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#shared_atom.
    def visitShared_atom(self, ctx:PCREParser.Shared_atomContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#literal.
    def visitLiteral(self, ctx:PCREParser.LiteralContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#cc_literal.
    def visitCc_literal(self, ctx:PCREParser.Cc_literalContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#shared_literal.
    def visitShared_literal(self, ctx:PCREParser.Shared_literalContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#octal_char_strict0.
    def visitOctal_char_strict0(self, ctx:PCREParser.Octal_char_strict0Context):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#number.
    def visitNumber(self, ctx:PCREParser.NumberContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#octal_char.
    def visitOctal_char(self, ctx:PCREParser.Octal_charContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#octal_digit.
    def visitOctal_digit(self, ctx:PCREParser.Octal_digitContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#digits.
    def visitDigits(self, ctx:PCREParser.DigitsContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#digit.
    def visitDigit(self, ctx:PCREParser.DigitContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#name.
    def visitName(self, ctx:PCREParser.NameContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#alpha_nums.
    def visitAlpha_nums(self, ctx:PCREParser.Alpha_numsContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by PCREParser#letter.
    def visitLetter(self, ctx:PCREParser.LetterContext):
        return self.visitChildren(ctx)



del PCREParser