"""Soul Loop Soul 0.3 語言層（Layer 1）公開介面。"""

from soul_lang.language.ast_nodes import AssignmentNode, BlockNode, CommandNode, ProgramAST
from soul_lang.language.elvish import (
    is_elvish_dialect,
    is_sealed_elvish,
    seal_souls_elvish,
    unseal_souls_elvish,
)
from soul_lang.language.evolution import (
    LATEST_SOULS_SCHEMA_VERSION,
    ArchitectureInspection,
    SoulsUpgradeResult,
    evolve_ir,
    inspect_souls_architecture,
    upgrade_souls_project,
    upgrade_souls_source,
)
from soul_lang.language.ir import SoulIR
from soul_lang.language.normalizer import NormalizationResult, normalize_source
from soul_lang.language.parser import compile_file, compile_ir, parse_ast
from soul_lang.language.semantic import SemanticValidationResult, validate_ir
from soul_lang.language.transpiler import (
    TranspileResult,
    detect_souls_dialect,
    emit_ir,
    translate_souls_file,
    transpile_souls,
)

__all__ = [
    "LATEST_SOULS_SCHEMA_VERSION",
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
    "is_elvish_dialect",
    "is_sealed_elvish",
    "seal_souls_elvish",
    "unseal_souls_elvish",
    "TranspileResult",
    "detect_souls_dialect",
    "emit_ir",
    "transpile_souls",
    "translate_souls_file",
    "ArchitectureInspection",
    "SoulsUpgradeResult",
    "inspect_souls_architecture",
    "evolve_ir",
    "upgrade_souls_source",
    "upgrade_souls_project",
]
