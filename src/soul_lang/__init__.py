"""Soul Loop Soul（自循環降靈）程式語言與自適應降靈核心套件。"""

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
    SoulEntity,
    UserReviewOverride,
)
from soul_lang.errors import SoulError, SoulErrorCode

__version__ = "0.2.1"

__all__ = [
    "__version__",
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
    "SoulEntity",
    "UserReviewOverride",
]
