"""資源管理與調度層（Resource Orchestrator，規格書第 17 節）。

不直接操控底層 GPU 驅動，而是透過標準系統資訊與執行框架探測能力，
依據 7 種排程策略（AUTO / BALANCED / PERFORMANCE / LOW_COST / LOCAL_FIRST / CLOUD_FIRST / PRIVACY_FIRST）
提供資源配置與任務分派建議。
"""

from __future__ import annotations

import os
import platform
from typing import Any

from pydantic import BaseModel, Field

VALID_STRATEGIES = {
    "AUTO",
    "BALANCED",
    "PERFORMANCE",
    "LOW_COST",
    "LOCAL_FIRST",
    "CLOUD_FIRST",
    "PRIVACY_FIRST",
}


class HardwareSnapshot(BaseModel):
    """本機運算環境硬體能力快照。"""

    os_name: str
    cpu_cores: int
    gpu_backend: str = "CPU_ONLY"  # CUDA / METAL / CPU_ONLY
    gpu_available: bool = False


class ResourcePolicy(BaseModel):
    """使用者宣告的 RESOURCE 排程政策。"""

    cpu: str = "AUTO"
    gpu: str = "AUTO"
    memory_max: str | None = None
    model: str = "AUTO"
    strategy: str = "BALANCED"


class ResourceOrchestrator:
    """Soul Loop Soul Layer 3 資源調度器。"""

    def __init__(self, policy: ResourcePolicy | None = None) -> None:
        self.policy = policy or ResourcePolicy()
        self.hardware = self._probe_hardware()

    @staticmethod
    def _probe_hardware() -> HardwareSnapshot:
        """唯讀探測 CPU 核心數與可選深度學習加速器後端（不觸發重度初始化）。"""
        cpu_cores = os.cpu_count() or 1
        os_name = f"{platform.system()} {platform.release()}"
        gpu_backend = "CPU_ONLY"
        gpu_available = False

        # 若為 Apple Silicon macOS，標示支援 Metal 潛力；Windows/Linux 僅以輕量檢查避免載入過慢
        if platform.system() == "Darwin" and platform.machine() == "arm64":
            gpu_backend = "METAL"
            gpu_available = True

        return HardwareSnapshot(
            os_name=os_name,
            cpu_cores=cpu_cores,
            gpu_backend=gpu_backend,
            gpu_available=gpu_available,
        )

    def apply_config(
        self,
        *,
        cpu: str = "AUTO",
        gpu: str = "AUTO",
        memory_max: str | None = None,
        model: str = "AUTO",
        strategy: str = "BALANCED",
    ) -> None:
        """套用來自 `.souls` 中 `RESOURCE:` 區塊的配置。"""
        strat = strategy.upper()
        if strat not in VALID_STRATEGIES:
            strat = "BALANCED"
        self.policy = ResourcePolicy(
            cpu=cpu,
            gpu=gpu,
            memory_max=memory_max,
            model=model,
            strategy=strat,
        )

    def allocate_for_task(self, task_type: str) -> dict[str, Any]:
        """依據規格書第 17.4 節任務對照表回傳資源分派決策。"""
        task = task_type.upper()
        cpu_tasks = {"FILE_SCAN", "PARSE", "MARKDOWN_CONVERT", "ORGANIZE", "AGENT_COORDINATE"}
        if task in cpu_tasks:
            return {
                "task": task,
                "target_resource": "CPU",
                "cores_available": self.hardware.cpu_cores,
                "strategy": self.policy.strategy,
            }

        if task in {"LLM_INFERENCE", "SEMANTIC_ANALYSIS", "EMBEDDING"}:
            if self.policy.strategy in {"PRIVACY_FIRST", "LOCAL_FIRST"}:
                target = "LOCAL_GPU_OR_CPU" if self.hardware.gpu_available else "LOCAL_CPU_OLLAMA"
            elif self.policy.strategy == "CLOUD_FIRST":
                target = "CLOUD_API"
            else:
                target = "CLOUD_OR_LOCAL_AUTO"
            return {
                "task": task,
                "target_resource": target,
                "gpu_backend": self.hardware.gpu_backend,
                "strategy": self.policy.strategy,
            }

        return {"task": task, "target_resource": "CPU", "strategy": self.policy.strategy}
