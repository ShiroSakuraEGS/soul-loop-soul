"""Soul Loop Soul（自循環降靈）3.0 — 程式語言與自適應降靈核心套件。"""

from soul_lang.colab import (
    ColabSoulSession,
    LocalTransformersAdapter,
    download_demo_workspace,
    summon,
)
from soul_lang.core_api import FolderToSoulResult, SoulCoreAPI
from soul_lang.entities.schemas import (
    CreationMode,
    CreationRequest,
    DeploymentTarget,
    EntityManifest,
    EntityType,
    HarnessSpec,
    SoulEntity,
    UserReviewOverride,
)
from soul_lang.errors import SoulError, SoulErrorCode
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
from soul_lang.language.transpiler import (
    TranspileResult,
    detect_souls_dialect,
    emit_ir,
    translate_souls_file,
    transpile_souls,
)

__version__ = "3.0.0"

__all__ = [
    "__version__",
    "LATEST_SOULS_SCHEMA_VERSION",
    "summon",
    "download_demo_workspace",
    "ColabSoulSession",
    "LocalTransformersAdapter",
    "SoulError",
    "SoulErrorCode",
    "SoulCoreAPI",
    "FolderToSoulResult",
    "CreationMode",
    "CreationRequest",
    "DeploymentTarget",
    "EntityManifest",
    "EntityType",
    "HarnessSpec",
    "SoulEntity",
    "UserReviewOverride",
    "ArchitectureInspection",
    "SoulsUpgradeResult",
    "inspect_souls_architecture",
    "evolve_ir",
    "upgrade_souls_source",
    "upgrade_souls_project",
    "TranspileResult",
    "detect_souls_dialect",
    "emit_ir",
    "transpile_souls",
    "translate_souls_file",
    "is_elvish_dialect",
    "is_sealed_elvish",
    "seal_souls_elvish",
    "unseal_souls_elvish",
]
