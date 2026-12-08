"""Soul Loop Soul 0.3 — 函數式 `.souls` 架構自更新引擎（Schema Evolution Pipeline）。

當語言核心演進至新架構（例如加入 `HARNESS`、Pollinations Flux、`SECURITY`、`DEPLOY` 等 0.3 能力）時，
既有舊專案的 `.souls` 與 `.soul_package/entity.json` 可透過本模組的純函數式管線安全自我更新：

    source -> detect -> compile_ir -> inspect_architecture -> evolve_ir -> emit_ir -> validate_ir -> (optional commit)

核心安全保證：
1. **純函式無副作用**：`inspect_souls_architecture()`、`evolve_ir()`、`upgrade_souls_source()` 絕不修改輸入物件或磁碟。
2. **尊重使用者既有設定**：使用者已設好的角色名稱、性格、說話風格、目標、以及既有的 `HARNESS` 關閉政策絕不被覆寫。
3. **先驗證、先備份、再寫入**：`upgrade_souls_project()` 在落盤前必先通過編譯與靜態語義驗證，並建立時間戳備份檔。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from soul_lang.entities.schemas import HarnessSpec, SoulEntity
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language.elvish import seal_souls_elvish, unseal_souls_elvish
from soul_lang.language.ir import (
    AgentDefineOp,
    AssembleOp,
    CharacterDefineOp,
    DeployOp,
    HarnessConfigOp,
    IROperation,
    OpenChatOp,
    SecurityProfileOp,
    SoulIR,
    VerifyOp,
)
from soul_lang.language.parser import compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.language.transpiler import (
    DetectedDialect,
    Dialect,
    detect_souls_dialect,
    emit_ir,
)

LATEST_SOULS_SCHEMA_VERSION = "0.3.0"
_VERSION_BANNER_RE = re.compile(r"Soul\s+Loop\s+Soul\s+(\d+\.\d+(?:\.\d+)?)", re.IGNORECASE)


class ArchitectureInspection(BaseModel):
    """對一份 `.souls` 的架構世代與缺件診斷報告。"""

    detected_generation: str  # "0.1" / "0.2" / "0.3"
    declared_version: str | None = None
    target_version: str = LATEST_SOULS_SCHEMA_VERSION
    dialect: DetectedDialect
    has_security: bool = False
    has_deploy: bool = False
    has_harness: bool = False
    missing_blocks: list[str] = Field(default_factory=list)
    needs_upgrade: bool = False


class SoulsUpgradeResult(BaseModel):
    """函數式 `.souls` 自更新結果（同時支援純記憶體預覽與檔案寫回紀錄）。"""

    source_path: str
    from_generation: str
    to_version: str = LATEST_SOULS_SCHEMA_VERSION
    source_dialect: DetectedDialect
    target_dialect: str
    upgraded: bool = False
    dry_run: bool = True
    changes: list[str] = Field(default_factory=list)
    backup_path: str | None = None
    entity_json_updated: bool = False
    upgraded_code: str = ""


def inspect_souls_architecture(ir: SoulIR, source: str = "") -> ArchitectureInspection:
    """純函式：診斷 `.souls` 的架構版本與缺失的 0.3 核心區塊。"""
    dialect = detect_souls_dialect(source) if source else "en"
    m = _VERSION_BANNER_RE.search(source)
    declared_version = m.group(1) if m else None

    has_security = any(isinstance(op, SecurityProfileOp) for op in ir.operations)
    has_deploy = any(isinstance(op, DeployOp) for op in ir.operations)
    has_harness = any(isinstance(op, HarnessConfigOp) for op in ir.operations)
    has_v2_ops = any(
        op.operation in ("CREATE_SOUL", "CREATION_MODE", "INTERPRET_SOUL", "REVIEW_INFERENCE")
        for op in ir.operations
    )

    missing: list[str] = []
    if not has_deploy:
        missing.append("DEPLOY")
    if not has_security:
        missing.append("SECURITY")
    if not has_harness:
        missing.append("HARNESS")

    if has_harness and has_security and has_deploy and declared_version == LATEST_SOULS_SCHEMA_VERSION:
        gen = "0.3"
    elif has_harness:
        gen = "0.2.5"
    elif has_v2_ops or has_security or has_deploy:
        gen = "0.2"
    else:
        gen = "0.1"

    needs_upgrade = bool(missing) or (declared_version != LATEST_SOULS_SCHEMA_VERSION)
    return ArchitectureInspection(
        detected_generation=gen,
        declared_version=declared_version,
        target_version=LATEST_SOULS_SCHEMA_VERSION,
        dialect=dialect,
        has_security=has_security,
        has_deploy=has_deploy,
        has_harness=has_harness,
        missing_blocks=missing,
        needs_upgrade=needs_upgrade,
    )


def _infer_default_behavior_mode(ops: list[IROperation]) -> str:
    """依既有 IR 操作推斷最適合的預設行為模式（有啟用代理則為 AGENT，否則 CHARACTER）。"""
    has_active_agent = any(
        isinstance(op, AgentDefineOp)
        and (op.name != "DEFAULT_AGENT" or bool(op.permissions.get("enabled", False)))
        for op in ops
    )
    has_char = any(isinstance(op, CharacterDefineOp) for op in ops)
    if has_active_agent and not has_char:
        return "AGENT"
    return "CHARACTER"


def evolve_ir(
    ir: SoulIR,
    *,
    default_image_provider: str = "POLLINATIONS",
    default_behavior_mode: str | None = None,
    enable_vibe_html: bool = True,
    enable_image_gen: bool = True,
) -> tuple[SoulIR, list[str]]:
    """純函式：將舊版 Canonical IR 無損演進至 0.3 架構，回傳全新 SoulIR 與變更清單。"""
    changes: list[str] = []
    existing_ops = [op.model_copy(deep=True) for op in ir.operations]

    has_deploy = any(isinstance(op, DeployOp) for op in existing_ops)
    has_security = any(isinstance(op, SecurityProfileOp) for op in existing_ops)
    has_harness = any(isinstance(op, HarnessConfigOp) for op in existing_ops)

    injected: list[IROperation] = []
    if not has_deploy:
        injected.append(DeployOp(target="LOCAL", options={"offline_capable": True}))
        changes.append("補齊 0.3 `DEPLOY` 部署區塊（預設 LOCAL、離線可用）")

    if not has_security:
        injected.append(
            SecurityProfileOp(
                file_access="READ_ONLY",
                external_tools="REQUIRE_APPROVAL",
                code_execution="DISABLED",
            )
        )
        changes.append("補齊 0.3 `SECURITY` 安全治理區塊（僅限讀取、外部工具需審批、停用程式碼執行）")

    if not has_harness:
        mode = (default_behavior_mode or _infer_default_behavior_mode(existing_ops)).upper()
        provider = default_image_provider.upper()
        injected.append(
            HarnessConfigOp(
                vibe_html=enable_vibe_html,
                html_preview=enable_vibe_html,
                image_gen=enable_image_gen,
                image_provider=provider,
                behavior_mode=mode,
            )
        )
        changes.append(
            f"補齊 0.3 `HARNESS` 能力擴展區塊（vibe_html={enable_vibe_html}, "
            f"image_gen={enable_image_gen}, image_provider={provider}, behavior_mode={mode}）"
        )

    # 將新增區塊安插在組裝／驗證／開啟聊天之前，維持語意流暢
    new_ops: list[IROperation] = []
    inserted = False
    for op in existing_ops:
        if not inserted and injected and isinstance(op, (AssembleOp, VerifyOp, OpenChatOp)):
            new_ops.extend(injected)
            inserted = True
        new_ops.append(op)
    if not inserted and injected:
        new_ops.extend(injected)

    # 若原檔缺少 PROJECT 封裝，自動補上專案名以符合 0.3 結構
    project_name = ir.project_name
    if not project_name:
        first_char = next((op.name for op in existing_ops if isinstance(op, CharacterDefineOp)), None)
        first_agent = next((op.name for op in existing_ops if isinstance(op, AgentDefineOp)), None)
        stem = Path(ir.source_name).stem if ir.source_name not in ("<memory>", "") else "Soul_Project"
        project_name = first_char or first_agent or stem or "Soul_Project"
        changes.append(f"封裝頂層 `PROJECT \"{project_name}\" ... END` 結構")

    if ir.ir_version != LATEST_SOULS_SCHEMA_VERSION or not changes:
        if ir.ir_version != LATEST_SOULS_SCHEMA_VERSION:
            changes.append(f"更新架構標記至 Soul Loop Soul {LATEST_SOULS_SCHEMA_VERSION}")

    evolved = SoulIR(
        ir_version=LATEST_SOULS_SCHEMA_VERSION,
        source_name=ir.source_name,
        project_name=project_name,
        operations=new_ops,
        warnings=list(ir.warnings),
    )
    return evolved, changes


def upgrade_souls_source(
    source: str,
    *,
    target_dialect: Dialect | None = None,
    default_image_provider: str = "POLLINATIONS",
    default_behavior_mode: str | None = None,
    key: str | None = None,
    decryption_key: str | None = None,
    source_name: str = "<memory>",
) -> SoulsUpgradeResult:
    """純函式（`str -> SoulsUpgradeResult`）：將舊版 `.souls` 原始碼自更新為 0.3 架構。

    - 若未指定 `target_dialect`，自動維持原檔方言（`zh` / `en` / `elvish`）。
    - 若原檔為精靈語加密封印（`elvish_sealed`），傳入 `decryption_key` 即可自動解封升級，
      並以 `key or decryption_key` 重新加密封印寫回！
    """
    src_dialect = detect_souls_dialect(source)
    plain_source = source
    was_sealed = src_dialect == "elvish_sealed"
    if was_sealed:
        plain_source = unseal_souls_elvish(source, decryption_key or "")

    ir = compile_ir(plain_source, source_name=source_name)
    validate_ir(ir)
    inspection = inspect_souls_architecture(ir, source=plain_source)

    # 決定輸出方言
    if target_dialect is not None:
        emit_dialect: Dialect = target_dialect
    elif was_sealed:
        inner_dialect = detect_souls_dialect(plain_source)
        emit_dialect = inner_dialect if inner_dialect in ("zh", "en", "elvish") else "elvish"  # type: ignore[assignment]
    else:
        emit_dialect = src_dialect  # type: ignore[assignment]

    evolved_ir, changes = evolve_ir(
        ir,
        default_image_provider=default_image_provider,
        default_behavior_mode=default_behavior_mode,
    )
    validate_ir(evolved_ir)
    upgraded_plain = emit_ir(evolved_ir, dialect=emit_dialect)

    # 確保升級後原始碼 100% 可重新編譯與通過語義驗證
    recompiled = compile_ir(upgraded_plain, source_name=f"<upgraded:{source_name}>")
    validate_ir(recompiled)

    final_code = upgraded_plain
    final_dialect: str = emit_dialect
    effective_seal_key = key or (decryption_key if was_sealed and target_dialect is None else None)
    if effective_seal_key:
        final_code = seal_souls_elvish(upgraded_plain, effective_seal_key)
        final_dialect = "elvish_sealed"

    actually_changed = inspection.needs_upgrade or (final_dialect != src_dialect) or bool(key)
    if not actually_changed:
        changes = []

    return SoulsUpgradeResult(
        source_path=source_name,
        from_generation=inspection.detected_generation,
        to_version=LATEST_SOULS_SCHEMA_VERSION,
        source_dialect=src_dialect,
        target_dialect=final_dialect,
        upgraded=actually_changed,
        dry_run=True,
        changes=changes,
        upgraded_code=final_code,
    )


def _sync_entity_json_schema(package_dir: Path, upgraded_ir: SoulIR) -> bool:
    """同步更新 `.soul_package/entity.json` 的 `schema_version` 與 `harness` 設定。"""
    entity_file = package_dir / "entity.json"
    if not entity_file.is_file():
        return False
    raw = json.loads(entity_file.read_text(encoding="utf-8"))
    entity = SoulEntity.model_validate(raw)

    changed = False
    if entity.schema_version != LATEST_SOULS_SCHEMA_VERSION:
        entity.schema_version = LATEST_SOULS_SCHEMA_VERSION
        changed = True

    harness_op = next((op for op in upgraded_ir.operations if isinstance(op, HarnessConfigOp)), None)
    if harness_op is not None:
        # 若資料夾存在鎖定版 `00_角色設定.md`，升級時維持老師鎖定的 `behavior_mode = "character"`
        from soul_lang.design.edu_designer import load_locked_persona

        locked = load_locked_persona(package_dir.parent, package_dir=package_dir)
        effective_behavior = (
            "character"
            if (locked and locked.get("locked") is True)
            else harness_op.behavior_mode.lower()
        )
        new_harness = HarnessSpec(
            vibe_html=harness_op.vibe_html,
            html_preview=harness_op.html_preview,
            image_gen=harness_op.image_gen,
            image_provider=harness_op.image_provider.lower(),
            behavior_mode=effective_behavior,
        )
        if entity.harness != new_harness:
            entity.harness = new_harness
            changed = True

    if changed:
        entity_file.write_text(
            json.dumps(entity.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return changed


def upgrade_souls_project(
    target: str | Path,
    *,
    target_dialect: Dialect | None = None,
    default_image_provider: str = "POLLINATIONS",
    default_behavior_mode: str | None = None,
    key: str | None = None,
    decryption_key: str | None = None,
    dry_run: bool = False,
    backup: bool = True,
) -> list[SoulsUpgradeResult]:
    """對單一 `.souls` 檔案或整個專案資料夾執行安全架構自更新（先備份、先驗證、同步 entity.json）。"""
    path = Path(target).resolve()
    if not path.exists():
        raise SoulError(
            SoulErrorCode.S001,
            reason=f"找不到要更新的目標路徑：`{path}`。",
            location="language.evolution.upgrade_souls_project",
            resource=str(path),
        )

    targets: list[Path] = []
    if path.is_file():
        targets.append(path)
    else:
        for p in sorted(path.glob("*.souls")):
            if p.is_file():
                targets.append(p)
        pkg_dir = path / ".soul_package"
        if pkg_dir.is_dir():
            for p in sorted(pkg_dir.glob("*.souls")):
                if p.is_file():
                    targets.append(p)

    if not targets:
        raise SoulError(
            SoulErrorCode.S001,
            reason=f"在 `{path}` 中找不到任何 `.souls` 檔案可更新。",
            location="language.evolution.upgrade_souls_project",
            resource=str(path),
        )

    results: list[SoulsUpgradeResult] = []
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    for file_path in targets:
        raw = file_path.read_text(encoding="utf-8")
        res = upgrade_souls_source(
            raw,
            target_dialect=target_dialect,
            default_image_provider=default_image_provider,
            default_behavior_mode=default_behavior_mode,
            key=key,
            decryption_key=decryption_key,
            source_name=str(file_path),
        )
        res.dry_run = dry_run

        if not dry_run and res.upgraded:
            if backup:
                bak_path = file_path.with_name(f"{file_path.name}.bak.{stamp}")
                bak_path.write_text(raw, encoding="utf-8")
                res.backup_path = str(bak_path)
            file_path.write_text(res.upgraded_code, encoding="utf-8")

            # 若同專案含 `.soul_package/entity.json`，同步更新 entity schema
            pkg_candidate = (
                file_path.parent
                if (file_path.parent / "entity.json").is_file()
                else file_path.parent / ".soul_package"
            )
            if (pkg_candidate / "entity.json").is_file():
                plain_for_ir = (
                    unseal_souls_elvish(res.upgraded_code, key or decryption_key or "")
                    if res.target_dialect == "elvish_sealed"
                    else res.upgraded_code
                )
                upgraded_ir = compile_ir(plain_for_ir, source_name=str(file_path))
                res.entity_json_updated = _sync_entity_json_schema(pkg_candidate, upgraded_ir)

        results.append(res)

    return results
