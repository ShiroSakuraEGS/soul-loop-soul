"""Soul Loop Soul 語言層（Layer 1）公開介面。"""

from soul_lang.language.ast_nodes import AssignmentNode, BlockNode, CommandNode, ProgramAST
from soul_lang.language.ir import SoulIR
from soul_lang.language.normalizer import NormalizationResult, normalize_source
from soul_lang.language.parser import compile_file, compile_ir, parse_ast
from soul_lang.language.semantic import SemanticValidationResult, validate_ir

__all__ = [
    "AssignmentNode",
    "BlockNode",
    "CommandNode",
    "ProgramAST",
    "SoulIR",
    "NormalizationResult",
    "normalize_source",
    "parse_ast",
    "compile_ir",
    "compile_file",
    "SemanticValidationResult",
    "validate_ir",
]
