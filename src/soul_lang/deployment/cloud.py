"""Soul Loop Soul v0.2 — Cloud Deployment Adapter（雲端部署與資料隱私邊界檢查）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from soul_lang.deployment.base import DeploymentAdapter, DeploymentReport
from soul_lang.entities.schemas import DeploymentTarget, EntityManifest, SoulEntity
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.security.secrets import SecretManager


class CloudDeploymentAdapter(DeploymentAdapter):
    """檢查並準備將 Portable Soul Entity 部署至雲端服務端點。

    隱私邊界：
    - 嚴格尊重 `entity.governance.allow_cloud_memory_sync`（預設 False），
      若未授權雲端同步，僅部署無狀態或獨立雲端會話設定，不將本機 SQLite 記憶上傳。
    - 不會把任何機密明文寫入部署清單，只引用環境變數名稱。
    """

    target = DeploymentTarget.CLOUD

    def __init__(self, *, model_registry: ModelRegistry | None = None) -> None:
        self.model_registry = model_registry or ModelRegistry(secret_manager=SecretManager())

    def _load_package(self, package_dir: str | Path) -> tuple[Path, SoulEntity, EntityManifest]:
        pkg = Path(package_dir).resolve()
        entity = SoulEntity.model_validate(json.loads((pkg / "entity.json").read_text(encoding="utf-8")))
        manifest = EntityManifest.model_validate(json.loads((pkg / "entity.manifest.json").read_text(encoding="utf-8")))
        return pkg, entity, manifest

    def check_compatibility(self, package_dir: str | Path) -> DeploymentReport:
        """檢查雲端部署前置條件、模型供應商與資料隱私同步限制。"""
        pkg, entity, manifest = self._load_package(package_dir)
        missing: list[str] = []
        warnings: list[str] = []

        statuses = self.model_registry.check_providers(probe_local=False)
        cloud_available = [s.provider for s in statuses if s.available and s.provider != "ollama"]
        if not cloud_available:
            missing.append("缺少雲端模型憑證（請設定 GEMINI_API_KEY 或 OPENAI_API_KEY）")

        if not entity.governance.allow_cloud_memory_sync:
            warnings.append("本機隱私保護生效（allow_cloud_memory_sync=False）：本機 SQLite 記憶不會自動上傳雲端。")

        return DeploymentReport(
            entity_id=entity.entity_id,
            entity_name=entity.name,
            target=DeploymentTarget.CLOUD,
            compatible=True,  # Entity 規格本身與雲端完全相容；若缺憑證會清楚列於 missing_requirements
            deployed=False,
            status="ready" if not missing else "requires_approval",
            capabilities_enabled=[c for c in manifest.capabilities if c != "embodied_actions"],
            missing_requirements=missing,
            warnings=warnings,
            details={
                "available_cloud_providers": cloud_available,
                "allow_cloud_memory_sync": entity.governance.allow_cloud_memory_sync,
                "package_dir": str(pkg),
            },
        )

    def deploy(
        self,
        package_dir: str | Path,
        *,
        approved_by_user: bool = False,
        options: dict[str, Any] | None = None,
    ) -> DeploymentReport:
        """產出雲端部署設定套件（須經使用者授權，避免未授權外傳任何本機資料）。"""
        report = self.check_compatibility(package_dir)
        if not approved_by_user:
            report.deployed = False
            report.status = "requires_approval"
            report.warnings.append("雲端部署屬於外部網路操作，需明確設定 approved_by_user=True 才可執行。")
            return report

        pkg, entity, _ = self._load_package(package_dir)
        cloud_bundle = {
            "entity_id": entity.entity_id,
            "name": entity.name,
            "entity_type": entity.entity_type.value,
            "deployment_target": "cloud",
            "model_provider": entity.model.provider,
            "memory_sync_allowed": entity.governance.allow_cloud_memory_sync,
            "secret_env_refs": ["GEMINI_API_KEY", "OPENAI_API_KEY"],
            "endpoint_profile": (options or {}).get("endpoint_profile", "serverless-http"),
        }
        cloud_manifest_path = pkg / "cloud_deploy_plan.json"
        cloud_manifest_path.write_text(
            json.dumps(cloud_bundle, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        report.deployed = True
        report.status = "deployed"
        report.runtime_endpoint = f"cloud://{entity.entity_id}"
        report.details["cloud_deploy_plan"] = str(cloud_manifest_path)
        return report
