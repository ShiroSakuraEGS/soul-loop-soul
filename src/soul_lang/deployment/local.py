"""Soul Loop Soul v0.2 — Local Deployment Adapter（本機離線優先部署）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from soul_lang.deployment.base import DeploymentAdapter, DeploymentReport
from soul_lang.entities.schemas import DeploymentTarget, EntityManifest, SoulEntity
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.security.secrets import SecretManager


class LocalDeploymentAdapter(DeploymentAdapter):
    """將 Portable Soul Entity 部署至本機環境（支援離線 SQLite 記憶與本機知識庫）。"""

    target = DeploymentTarget.LOCAL

    def __init__(
        self,
        *,
        model_registry: ModelRegistry | None = None,
        probe_local_models: bool = False,
    ) -> None:
        self.model_registry = model_registry or ModelRegistry(secret_manager=SecretManager())
        self.probe_local_models = probe_local_models
        self._active_runtimes: dict[str, SoulEntityRuntime] = {}

    def _load_package(self, package_dir: str | Path) -> tuple[Path, SoulEntity, EntityManifest]:
        pkg = Path(package_dir).resolve()
        entity = SoulEntity.model_validate(json.loads((pkg / "entity.json").read_text(encoding="utf-8")))
        manifest = EntityManifest.model_validate(json.loads((pkg / "entity.manifest.json").read_text(encoding="utf-8")))
        return pkg, entity, manifest

    def check_compatibility(self, package_dir: str | Path) -> DeploymentReport:
        """檢查本機檔案、SQLite 記憶路徑、知識索引與模型連線就緒度。"""
        pkg, entity, manifest = self._load_package(package_dir)
        missing: list[str] = []
        warnings: list[str] = []

        if not (pkg / entity.knowledge.index).exists():
            missing.append(f"缺少知識庫索引 `{entity.knowledge.index}`")
        if entity.memory.persistent and not (pkg / entity.memory.storage_path).parent.exists():
            missing.append(f"缺少記憶目錄 `{entity.memory.storage_path}`")

        adapter = self.model_registry.select_adapter(probe_local=self.probe_local_models)
        if adapter is None:
            warnings.append("本機目前為離線模式（未偵測到 Ollama 或雲端 API Key），將使用離線知識檢索回應。")

        return DeploymentReport(
            entity_id=entity.entity_id,
            entity_name=entity.name,
            target=DeploymentTarget.LOCAL,
            compatible=len(missing) == 0,
            deployed=False,
            status="ready" if not missing else "failed",
            capabilities_enabled=list(manifest.capabilities),
            missing_requirements=missing,
            warnings=warnings,
            details={
                "package_dir": str(pkg),
                "offline_capable": True,
                "active_model_provider": adapter.provider_name if adapter else None,
            },
        )

    def deploy(
        self,
        package_dir: str | Path,
        *,
        approved_by_user: bool = False,
        options: dict[str, Any] | None = None,
    ) -> DeploymentReport:
        """在本機啟動 `SoulEntityRuntime` 並回報部署狀態。"""
        report = self.check_compatibility(package_dir)
        if not report.compatible:
            return report

        runtime = SoulEntityRuntime.from_package(
            package_dir,
            model_registry=self.model_registry,
            probe_local_models=self.probe_local_models,
        )
        self._active_runtimes[runtime.entity.entity_id] = runtime

        report.deployed = True
        report.status = "deployed"
        report.runtime_endpoint = f"local://{runtime.entity.entity_id}"
        report.details["runtime_status"] = runtime.status()
        return report

    def get_runtime(self, entity_id: str) -> SoulEntityRuntime | None:
        """取得已於本機啟動的實體執行期。"""
        return self._active_runtimes.get(entity_id)
