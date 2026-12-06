"""Soul Loop Soul（自循環降靈）MCP 核心安全處理器（`SoulMCPService`）。

所有 MCP 工具共用本安全核心：
1. 強制鎖定 `--workspace` 路徑安全結界（越界觸發 S009）。
2. 所有回傳內容遞迴經過 Secret 遮蔽，絕不將明文 API Key 送給外部 AI。
3. 提供克制、冷靜、帶點科幻奇幻韻味的「自循環降靈」雙語系統訊息（both / zh / en）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from soul_lang.discovery.engine import DiscoveryEngine
from soul_lang.discovery.models import ResourceCategory
from soul_lang.errors import SoulError
from soul_lang.language.parser import compile_file, compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.mcp_server.lore import (
    LangMode,
    build_error_response,
    build_ritual_response,
    normalize_lang,
)
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.executor import SoulRuntime
from soul_lang.runtime.orchestrator import ResourceOrchestrator
from soul_lang.runtime.state_store import RuntimeStateStore
from soul_lang.security.permissions import PermissionPolicy
from soul_lang.transform.converter import DataTransformationEngine


class SoulMCPService:
    """受工作區安全結界保護的 Soul Loop Soul MCP 服務核心。"""

    def __init__(
        self,
        workspace_root: str | Path | None = None,
        *,
        default_lang: LangMode = "both",
    ) -> None:
        self.workspace_root = Path(workspace_root or Path.cwd()).resolve()
        self.default_lang: LangMode = normalize_lang(default_lang)
        self.policy = PermissionPolicy(allowed_roots=[str(self.workspace_root)])

    def _resolve_in_workspace(self, raw_path: str, *, operation: str = "read") -> Path:
        """將路徑解析並嚴格校驗是否位於工作區安全結界內（越界拋出 S009）。"""
        p = Path(raw_path)
        candidate = p.resolve() if p.is_absolute() else (self.workspace_root / p).resolve()
        return self.policy.ensure_path_allowed(candidate, operation=operation)

    def _pick_lang(self, lang: str | None) -> LangMode:
        return normalize_lang(lang) if lang else self.default_lang

    # -----------------------------------------------------------------------
    # Tool 1: 資源探索（soul_discover）
    # -----------------------------------------------------------------------
    def discover(self, folder_path: str = ".", *, lang: str | None = None) -> dict[str, Any]:
        """唯讀掃描目標資料夾，執行四層混合資源識別並回傳雙語探索結果。"""
        mode = self._pick_lang(lang)
        try:
            target = self._resolve_in_workspace(folder_path, operation="scan")
            inv = DiscoveryEngine(policy=self.policy).discover(target)

            secret_files = [r.relative_path for r in inv.resources if r.has_secrets]
            code_files = [r.relative_path for r in inv.resources if r.untrusted_executable]
            inj_files = [r.relative_path for r in inv.resources if r.prompt_injection_risk]

            zh = (
                f"[自循環降靈] 探索完成：於 `{target.name}` 掃描 {inv.total_files} 項資源，"
                f"建立 {len(inv.relationships)} 條關聯、偵測 {len(inv.duplicates)} 組重複檔。"
                + (f"（安全結界已偵測 {len(secret_files)} 份疑似明文憑證並遮蔽）" if secret_files else "")
                + (f"（已標記 {len(code_files)} 份外部腳本為 S016 預設封印）" if code_files else "")
            )
            en = (
                f"[Soul Loop Soul] Discovery complete: mapped {inv.total_files} resource(s), "
                f"{len(inv.relationships)} link(s), and {len(inv.duplicates)} duplicate group(s) in `{target.name}`."
                + (f" ({len(secret_files)} secret-bearing file(s) sealed & redacted)" if secret_files else "")
                + (f" ({len(code_files)} script(s) quarantined under S016)" if code_files else "")
            )

            return build_ritual_response(
                codename="DISCOVERY_COMPLETE",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data={
                    "workspace_root": str(self.workspace_root),
                    "target_path": str(target),
                    "total_files": inv.total_files,
                    "category_counts": inv.category_counts,
                    "security_summary": {
                        "secret_bearing_files": secret_files,
                        "untrusted_code_files": code_files,
                        "prompt_injection_flagged": inj_files,
                    },
                    "resources": [r.model_dump() for r in inv.resources],
                    "relationships": [e.model_dump() for e in inv.relationships],
                    "duplicates": [d.model_dump() for d in inv.duplicates],
                    "warnings": inv.warnings,
                },
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 2: 語法與迴路校驗（soul_verify）
    # -----------------------------------------------------------------------
    def verify(
        self,
        souls_code: str,
        *,
        source_name: str = "main.souls",
        lang: str | None = None,
    ) -> dict[str, Any]:
        """以零衝突 LALR(1) 編譯並執行靜態安全檢查，回傳 Canonical IR 或精準行號錯誤。"""
        mode = self._pick_lang(lang)
        try:
            ir = compile_ir(souls_code, source_name=source_name)
            validation = validate_ir(ir)
            op_names = [op.operation for op in ir.operations]

            zh = (
                f"[自循環降靈] 迴路校驗通過：`{source_name}` 已編譯為 {len(ir.operations)} 步確定性 Canonical IR"
                f"（專案：{ir.project_name or '未命名'}｜角色：{validation.declared_characters or '無'}｜"
                f"代理：{validation.declared_agents or '無'}）。"
            )
            en = (
                f"[Soul Loop Soul] Circuit verified: `{source_name}` compiled into {len(ir.operations)} "
                f"deterministic Canonical IR step(s) (project={ir.project_name or 'unnamed'}, "
                f"characters={validation.declared_characters}, agents={validation.declared_agents})."
            )
            return build_ritual_response(
                codename="VERIFY_PASSED",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data={
                    "valid": True,
                    "project_name": ir.project_name,
                    "operation_sequence": op_names,
                    "declared_characters": validation.declared_characters,
                    "declared_agents": validation.declared_agents,
                    "referenced_secrets": validation.referenced_secrets,
                    "warnings": validation.warnings,
                    "canonical_ir": ir.model_dump(),
                },
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 3: 自動起草並驗證 `.souls` 藍圖（soul_forge_blueprint）
    # -----------------------------------------------------------------------
    def forge_blueprint(
        self,
        folder_path: str = ".",
        *,
        entity_name: str = "Aiko",
        entity_kind: str = "CHARACTER",
        syntax_mode: str = "zh",
        personality: str = "溫柔、好奇、偶爾毒舌",
        goal: str | None = None,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """依據真實探索結果自動起草一份通過 LALR(1) 編譯驗證的 `.souls` 藍圖（zh / en / mixed）。"""
        mode = self._pick_lang(lang)
        try:
            target = self._resolve_in_workspace(folder_path, operation="scan")
            inv = DiscoveryEngine(policy=self.policy).discover(target)

            try:
                rel_target = "./" + target.relative_to(self.workspace_root).as_posix()
                if rel_target == "./.":
                    rel_target = "./"
            except ValueError:
                rel_target = target.as_posix()

            found_cats = {r.category for r in inv.resources}
            kind = entity_kind.strip().upper()
            smode = syntax_mode.strip().lower()
            safe_name = entity_name.replace('"', "").strip() or "Aiko"
            proj_name = f"{safe_name}_Soul_Project"

            if kind == "AGENT":
                agent_goal = (goal or f"Organize and verify intelligence resources in {rel_target}").replace('"', "'")
                mcp_lines = [
                    f'            MCP "./{r.relative_path}"'
                    for r in inv.resources
                    if r.category == ResourceCategory.MCP
                ][:3]
                tools_section = "\n".join(mcp_lines) if mcp_lines else '            MCP "./mcp/placeholder_server"'
                souls_code = (
                    f'PROJECT "{proj_name}"\n\n'
                    f'    DISCOVER "{rel_target}"\n'
                    f"    ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.\n"
                    f"    GENERATE RESOURCE REPORT.\n\n"
                    f"    CONVERT ALL SUPPORTED DOCUMENTS.\n"
                    f"    FORMAT:\n"
                    f"        MARKDOWN\n"
                    f"    PRESERVE ORIGINAL FILES.\n\n"
                    f"    ORGANIZE ALL RESOURCES.\n\n"
                    f'    AGENT "{safe_name}"\n'
                    f"        GOAL:\n"
                    f'            "{agent_goal}"\n'
                    f"        MODEL:\n"
                    f'            provider = "AUTO"\n'
                    f"        CAPABILITIES:\n"
                    f"            SEARCH\n"
                    f"            ANALYZE\n"
                    f"            SUMMARIZE\n"
                    f"            VERIFY\n"
                    f"        TOOLS:\n"
                    f"{tools_section}\n"
                    f"        MEMORY:\n"
                    f"            enabled = true\n"
                    f"        PERMISSIONS:\n"
                    f"            file_read = true\n"
                    f"            file_write = false\n"
                    f'            network_access = "APPROVAL_REQUIRED"\n'
                    f"    END\n\n"
                    f"    VERIFY KNOWLEDGE BASE.\n"
                    f"    VERIFY TOOL PERMISSIONS.\n\n"
                    f'    OPEN CHAT "{safe_name}"\n'
                    f"    MODE:\n"
                    f"        AGENT\n\n"
                    f"END\n"
                )
            elif smode == "en":
                traits = [t.strip() for t in personality.replace("、", ",").split(",") if t.strip()]
                traits_literal = ", ".join(f'"{t}"' for t in (traits or ["Gentle", "Curious", "Playful"]))
                souls_code = (
                    f'PROJECT "{proj_name}"\n\n'
                    f'    DISCOVER "{rel_target}"\n\n'
                    f"    IDENTIFY ALL:\n"
                    f"        LANGUAGE_MODELS\n"
                    f"        APIS\n"
                    f"        MCP_SERVERS\n"
                    f"        SYSTEM_PROMPTS\n"
                    f"        CHARACTER_PROFILES\n"
                    f"        KNOWLEDGE_FILES\n"
                    f"        MEMORY_DATA\n\n"
                    f"    ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.\n"
                    f"    GENERATE RESOURCE REPORT.\n\n"
                    f"    CONVERT ALL SUPPORTED DOCUMENTS.\n"
                    f"    FORMAT:\n"
                    f"        MARKDOWN\n"
                    f"    CREATE:\n"
                    f"        DOCUMENT_INDEX\n"
                    f"        KNOWLEDGE_BASE\n"
                    f"        METADATA\n"
                    f"    PRESERVE ORIGINAL FILES.\n\n"
                    f"    CLASSIFY:\n"
                    f"        SYSTEM_PROMPT\n"
                    f"        MODEL\n"
                    f"        API\n"
                    f"        MCP\n"
                    f"        CHARACTER\n"
                    f"        KNOWLEDGE\n"
                    f"        MEMORY\n"
                    f"        TOOLS\n"
                    f"    MOVE UNKNOWN RESOURCES TO:\n"
                    f'        "./unclassified"\n\n'
                    f'    CREATE CHARACTER "{safe_name}"\n'
                    f"    IDENTITY:\n"
                    f'        type = "AI Virtual Character"\n'
                    f"    PERSONALITY:\n"
                    f"        traits = [{traits_literal}]\n"
                    f"    LANGUAGE:\n"
                    f'        "Traditional Chinese"\n'
                    f"    USE DISCOVERED:\n"
                    f"        SYSTEM_PROMPT\n"
                    f"        MODEL\n"
                    f"        KNOWLEDGE\n"
                    f"        MEMORY\n\n"
                    f"    CONNECT AVAILABLE MODELS.\n"
                    f"    CONNECT AUTHORIZED APIS.\n"
                    f"    CONNECT AUTHORIZED MCP SERVERS.\n\n"
                    f"    VERIFY CHARACTER.\n"
                    f"    VERIFY MODEL CONNECTION.\n"
                    f"    VERIFY KNOWLEDGE BASE.\n"
                    f"    VERIFY TOOL PERMISSIONS.\n\n"
                    f'    OPEN CHAT "{safe_name}"\n\n'
                    f"END\n"
                )
            elif smode == "mixed":
                safe_p = personality.replace('"', "'")
                souls_code = (
                    f'PROJECT "{proj_name}"\n\n'
                    f'    探索 "{rel_target}"\n\n'
                    f"    IDENTIFY:\n"
                    f"        SYSTEM_PROMPT\n"
                    f"        MODEL\n"
                    f"        API\n"
                    f"        MCP\n"
                    f"        KNOWLEDGE\n"
                    f"        MEMORY\n\n"
                    f"    建立資源報告。\n"
                    f"    CONVERT ALL SUPPORTED DOCUMENTS.\n"
                    f"    PRESERVE ORIGINAL FILES.\n"
                    f"    整理所有資源。\n\n"
                    f'    召喚角色 "{safe_name}"\n'
                    f"    設定：\n"
                    f'        personality = "{safe_p}"\n'
                    f'        language = "Traditional Chinese"\n\n'
                    f"    VERIFY CHARACTER.\n"
                    f'    開啟角色 "{safe_name}" 的聊天介面。\n\n'
                    f"END\n"
                )
            else:
                safe_p = personality.replace('"', "'")
                souls_code = (
                    f'PROJECT "{proj_name}"\n\n'
                    f"    # 1. 探索所有資源\n"
                    f'    探索 "{rel_target}"\n\n'
                    f"    識別：\n"
                    f"        所有語言模型\n"
                    f"        所有 API\n"
                    f"        所有 MCP Server\n"
                    f"        所有 System Prompt\n"
                    f"        所有角色設定\n"
                    f"        所有知識文件\n"
                    f"        所有記憶資料\n\n"
                    f"    # 2. 關聯分析與資源報告\n"
                    f"    分析所有資源的用途及關係。\n"
                    f"    建立資源報告。\n\n"
                    f"    # 3. 轉換為 AI-Readable Markdown（保留原檔）\n"
                    f"    轉換所有支援的文件。\n"
                    f"    格式：\n"
                    f"        MARKDOWN\n"
                    f"    建立：\n"
                    f"        文件索引\n"
                    f"        知識庫\n"
                    f"        Metadata\n"
                    f"    保留原始文件。\n\n"
                    f"    # 4. Safe-by-Default 安全分類整理\n"
                    f"    將資源分類為：\n"
                    f"        SYSTEM_PROMPT\n"
                    f"        MODEL\n"
                    f"        API\n"
                    f"        MCP\n"
                    f"        CHARACTER\n"
                    f"        KNOWLEDGE\n"
                    f"        MEMORY\n"
                    f"        TOOLS\n"
                    f"    未能識別的資源放入：\n"
                    f'        "./unclassified"\n\n'
                    f"    # 5. 召喚與驗證 AI 角色\n"
                    f'    召喚角色 "{safe_name}"\n'
                    f"    設定：\n"
                    f'        身份 = "AI Virtual Character"\n'
                    f'        性格 = "{safe_p}"\n'
                    f'        語言 = "繁體中文"\n'
                    f"    使用：\n"
                    f"        已識別的 System Prompt\n"
                    f"        已識別的語言模型\n"
                    f"        已識別的知識庫\n"
                    f"        已識別的記憶\n\n"
                    f"    連接可用的模型。\n"
                    f"    連接已授權的 API。\n"
                    f"    連接已授權的 MCP Server。\n\n"
                    f"    驗證角色設定。\n"
                    f"    驗證模型連接。\n"
                    f"    驗證知識庫。\n"
                    f"    驗證工具權限。\n\n"
                    f'    開啟角色 "{safe_name}" 的聊天介面。\n\n'
                    f"END\n"
                )

            ir = compile_ir(souls_code, source_name=f"{safe_name.lower()}.souls")
            validation = validate_ir(ir)

            zh = (
                f"[自循環降靈] 藍圖鍛造完成：已依據 `{target.name}` 的 {inv.total_files} 份真實資源，"
                f"為 `{safe_name}`（{kind}）生成 `{smode}` 模式 `.souls` 並通過編譯驗證（{len(ir.operations)} 步 IR）。"
            )
            en = (
                f"[Soul Loop Soul] Blueprint forged: generated a verified `{smode}` `.souls` script for "
                f"`{safe_name}` ({kind}) from {inv.total_files} artifact(s) in `{target.name}` "
                f"({len(ir.operations)} IR operations)."
            )

            return build_ritual_response(
                codename="BLUEPRINT_FORGED",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data={
                    "entity_name": safe_name,
                    "entity_kind": kind,
                    "syntax_mode": smode,
                    "discovered_categories": sorted(c.value for c in found_cats),
                    "souls_code": souls_code,
                    "warnings": validation.warnings,
                    "operation_count": len(ir.operations),
                    "canonical_ir": ir.model_dump(),
                },
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 4: 資料轉換（soul_convert）
    # -----------------------------------------------------------------------
    def convert(
        self,
        source_dir: str,
        output_dir: str = "./soul_knowledge_output",
        *,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """將支援格式文件轉為 AI-Readable Markdown，保留原檔、遮蔽憑證並建立索引。"""
        mode = self._pick_lang(lang)
        try:
            src = self._resolve_in_workspace(source_dir, operation="read")
            out = self._resolve_in_workspace(output_dir, operation="copy")
            summary = DataTransformationEngine(policy=self.policy).convert_directory(
                src, out, preserve_original=True, create_index=True
            )

            zh = (
                f"[自循環降靈] 知識轉換完成：處理 `{src.name}` 共 {summary.total_processed} 份"
                f"（成功 {summary.succeeded}｜跳過 {summary.skipped}｜失敗 {summary.failed}），原始檔完整保留於 `original/`。"
            )
            en = (
                f"[Soul Loop Soul] Conversion complete: processed {summary.total_processed} file(s) from `{src.name}` "
                f"(succeeded={summary.succeeded}, skipped={summary.skipped}, failed={summary.failed}); originals preserved."
            )
            return build_ritual_response(
                codename="CONVERSION_COMPLETE",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data=summary.model_dump(),
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 5: 自循環降靈執行（soul_summon）
    # -----------------------------------------------------------------------
    def summon(
        self,
        souls_code_or_path: str,
        *,
        output_dir: str | None = None,
        dry_run: bool = True,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """執行 `.souls` 檔案或原始碼；預設 `dry_run=True` 預演，授權後設為 False 正式降靈組裝。"""
        mode = self._pick_lang(lang)
        try:
            raw = souls_code_or_path.strip()
            is_file_candidate = ("\n" not in raw) and raw.lower().endswith(".souls")
            if is_file_candidate:
                file_path = self._resolve_in_workspace(raw, operation="read")
                ir = compile_file(file_path)
                base_dir = file_path.parent
            else:
                ir = compile_ir(souls_code_or_path, source_name="summon.souls")
                base_dir = self.workspace_root

            validation = validate_ir(ir)
            plan_steps = [
                {"step": idx, "line": op.source_line, "operation": op.operation}
                for idx, op in enumerate(ir.operations, start=1)
            ]

            if dry_run:
                zh = (
                    f"[自循環降靈 // 預演模式] 已驗證 {len(plan_steps)} 步降靈計畫（尚未寫入磁碟）。"
                    "確認無誤後，以 `dry_run=false` 正式啟動安全複製與角色組裝。"
                )
                en = (
                    f"[Soul Loop Soul // Dry-Run] Verified {len(plan_steps)} summoning step(s) with zero disk writes. "
                    "Re-run with `dry_run=false` after user confirmation to assemble the safe-copy bundle."
                )
                return build_ritual_response(
                    codename="SUMMON_DRY_RUN",
                    zh_narration=zh,
                    en_narration=en,
                    lang=mode,
                    data={
                        "dry_run": True,
                        "project_name": ir.project_name,
                        "plan_steps": plan_steps,
                        "declared_characters": validation.declared_characters,
                        "declared_agents": validation.declared_agents,
                        "warnings": validation.warnings,
                    },
                )

            resolved_out = (
                self._resolve_in_workspace(output_dir, operation="copy")
                if output_dir
                else self._resolve_in_workspace(
                    f"./soul_output/{(ir.project_name or 'Soul_Summon').replace(' ', '_')}",
                    operation="copy",
                )
            )
            store = RuntimeStateStore(workspace_root=self.workspace_root)
            runtime = SoulRuntime(
                policy=self.policy,
                state_store=store,
                probe_local_models=False,
            )
            res = runtime.execute_ir(ir, output_dir=resolved_out, base_dir=base_dir)

            zh = (
                f"[自循環降靈] 降靈組裝完成：專案 `{res.project_name or 'Soul_Project'}` 狀態 `{res.final_state}`，"
                f"角色：{list(res.characters.keys()) or '無'}｜代理：{list(res.agents.keys()) or '無'}（原檔零改動）。"
            )
            en = (
                f"[Soul Loop Soul] Summoning complete: project `{res.project_name or 'Soul_Project'}` reached "
                f"`{res.final_state}` (characters={list(res.characters.keys())}, agents={list(res.agents.keys())}; originals untouched)."
            )
            return build_ritual_response(
                codename="SUMMON_COMPLETE",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data={
                    "dry_run": False,
                    "project_name": res.project_name,
                    "final_state": res.final_state,
                    "output_dir": res.output_dir,
                    "characters": res.characters,
                    "agents": res.agents,
                    "verifications": [v.model_dump() for v in res.verifications],
                    "chat_readiness": res.chat_readiness,
                    "logs": res.logs,
                    "warnings": res.warnings,
                },
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 6: 安全結界審計（soul_security_audit）
    # -----------------------------------------------------------------------
    def security_audit(self, target_path: str = ".", *, lang: str | None = None) -> dict[str, Any]:
        """針對指定資料夾或 `.souls` 進行明文憑證、未授權腳本（S016）與 Prompt Injection 審計。"""
        mode = self._pick_lang(lang)
        try:
            resolved = self._resolve_in_workspace(target_path, operation="scan")
            if resolved.is_file() and resolved.suffix.lower() == ".souls":
                ir = compile_file(resolved)
                val = validate_ir(ir)
                findings = {
                    "target_type": "souls_file",
                    "valid": val.is_valid,
                    "referenced_secrets": val.referenced_secrets,
                    "warnings": val.warnings,
                }
                risk_count = len(val.warnings)
            else:
                inv = DiscoveryEngine(policy=self.policy).discover(resolved)
                secret_items = [
                    {"file": r.relative_path, "secret_types": r.secret_types}
                    for r in inv.resources
                    if r.has_secrets
                ]
                code_items = [
                    {"file": r.relative_path, "format": r.detected_format, "ward": "S016_BLOCKED_BY_DEFAULT"}
                    for r in inv.resources
                    if r.untrusted_executable
                ]
                inj_items = [
                    {"file": r.relative_path, "patterns": r.injection_patterns}
                    for r in inv.resources
                    if r.prompt_injection_risk
                ]
                risk_count = len(secret_items) + len(code_items) + len(inj_items)
                findings = {
                    "target_type": "directory",
                    "total_scanned": inv.total_files,
                    "secret_exposures": secret_items,
                    "untrusted_executables": code_items,
                    "prompt_injection_risks": inj_items,
                    "duplicate_groups": [d.model_dump() for d in inv.duplicates],
                }

            zh = f"[自循環降靈] 安全結界審計完成：於 `{resolved.name}` 檢出 {risk_count} 項安全提醒，皆受 Safe-by-Default 保護。"
            en = f"[Soul Loop Soul] Security audit complete: surfaced {risk_count} advisory item(s) in `{resolved.name}` under Safe-by-Default wards."
            return build_ritual_response(
                codename="SECURITY_AUDIT_COMPLETE",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data={"target": str(resolved), "risk_count": risk_count, "findings": findings},
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 7: 執行期共鳴狀態（soul_status）
    # -----------------------------------------------------------------------
    def status(self, *, lang: str | None = None) -> dict[str, Any]:
        """回傳目前執行期快照、已組裝角色／代理、硬體算力與模型供應商可用狀態。"""
        mode = self._pick_lang(lang)
        store = RuntimeStateStore(workspace_root=self.workspace_root)
        snap = store.load()
        orch = ResourceOrchestrator()
        providers = ModelRegistry().check_providers(probe_local=False)

        state_name = snap.state if snap else "IDLE"
        chars = list(snap.assembled_characters.keys()) if snap else []
        agents = list(snap.assembled_agents.keys()) if snap else []

        zh = (
            f"[自循環降靈] 狀態共鳴：目前為 `{state_name}`｜角色：{chars or '無'}｜"
            f"代理：{agents or '無'}｜運算環境：{orch.hardware.cpu_cores} 核心 CPU（{orch.hardware.gpu_backend}）。"
        )
        en = (
            f"[Soul Loop Soul] Status resonance: state=`{state_name}` | characters={chars} | "
            f"agents={agents} | compute={orch.hardware.cpu_cores} CPU cores ({orch.hardware.gpu_backend})."
        )
        return build_ritual_response(
            codename="STATUS_REPORT",
            zh_narration=zh,
            en_narration=en,
            lang=mode,
            data={
                "workspace_root": str(self.workspace_root),
                "runtime_snapshot": snap.model_dump() if snap else None,
                "hardware": orch.hardware.model_dump(),
                "model_providers": [
                    {"provider": p.provider, "available": p.available, "detail": p.detail}
                    for p in providers
                ],
            },
        )
