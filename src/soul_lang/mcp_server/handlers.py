"""Soul Loop Soul MCP 核心安全處理器（`SoulMCPService`）。

所有透過 MCP 暴露的 7 大操作皆由本類別驅動，確保：
1. 嚴格鎖定 `--workspace` 路徑結界（越界存取立即拋出 S009）。
2. 所有回傳內容遞迴經過 Secret 憑證遮蔽，絕不外洩明文 API Key 給外部 AI。
3. 每個回應皆附帶中英雙語（或單語）科幻×奇幻中二儀式敘事與標準機器可讀資料。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from soul_lang.discovery.engine import DiscoveryEngine
from soul_lang.discovery.models import ResourceCategory
from soul_lang.errors import SoulError, SoulErrorCode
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
    """受工作區安全結界保護的 Soul Loop Soul MCP 業務服務核心。"""

    def __init__(
        self,
        workspace_root: str | Path | None = None,
        *,
        default_lang: LangMode = "both",
    ) -> None:
        self.workspace_root = Path(workspace_root or Path.cwd()).resolve()
        self.default_lang: LangMode = normalize_lang(default_lang)
        # 強制鎖定所有存取僅限於 workspace_root 結界內
        self.policy = PermissionPolicy(allowed_roots=[str(self.workspace_root)])

    def _resolve_in_workspace(self, raw_path: str, *, operation: str = "read") -> Path:
        """將相對或絕對路徑解析並嚴格校驗是否落在工作區安全結界內（越界拋 S009）。"""
        p = Path(raw_path)
        candidate = p.resolve() if p.is_absolute() else (self.workspace_root / p).resolve()
        return self.policy.ensure_path_allowed(candidate, operation=operation)

    def _pick_lang(self, lang: str | None) -> LangMode:
        return normalize_lang(lang) if lang else self.default_lang

    # -----------------------------------------------------------------------
    # Tool 1: 星域探索（soul_astral_discover）
    # -----------------------------------------------------------------------
    def astral_discover(self, folder_path: str = ".", *, lang: str | None = None) -> dict[str, Any]:
        """唯讀掃描目標資料夾，執行四層混合識別並回傳雙語星域探索報告。"""
        mode = self._pick_lang(lang)
        try:
            target = self._resolve_in_workspace(folder_path, operation="scan")
            engine = DiscoveryEngine(policy=self.policy)
            inv = engine.discover(target)

            secret_files = [r.relative_path for r in inv.resources if r.has_secrets]
            code_files = [r.relative_path for r in inv.resources if r.untrusted_executable]
            inj_files = [r.relative_path for r in inv.resources if r.prompt_injection_risk]

            zh = (
                f"【星域掃描完畢 // 靈質共鳴鎖定】已於星域 `{target.name}` 捕獲 {inv.total_files} 枚智能碎片，"
                f"推導出 {len(inv.relationships)} 條靈魂連線與 {len(inv.duplicates)} 組鏡像重複檔。"
                + (f" ⚠ 絕密封印已偵測 {len(secret_files)} 份含秘鑰檔案並強制遮蔽！" if secret_files else "")
                + (f" 🛡 已將 {len(code_files)} 份外部腳本標記為禁忌術式（S016 預設封印）。" if code_files else "")
            )
            en = (
                f"[ASTRAL SCAN COMPLETE // ETHERIC LOCK ESTABLISHED] Captured {inv.total_files} intelligence shards "
                f"in sector `{target.name}`, mapping {len(inv.relationships)} relational filaments and "
                f"{len(inv.duplicates)} duplicate clusters."
                + (f" Warning: {len(secret_files)} secret-bearing file(s) sealed and redacted." if secret_files else "")
                + (f" Guard: {len(code_files)} executable script(s) quarantined under S016." if code_files else "")
            )

            return build_ritual_response(
                codename="ASTRAL_DISCOVERY_COMPLETE",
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
    # Tool 2: 詠唱術式校驗（soul_verify_incantation）
    # -----------------------------------------------------------------------
    def verify_incantation(
        self,
        souls_code: str,
        *,
        source_name: str = "incantation.souls",
        lang: str | None = None,
    ) -> dict[str, Any]:
        """以嚴格 LALR(1) 編譯並靜態檢查 `.souls` 術式，回傳 Canonical IR 或精準錯誤。"""
        mode = self._pick_lang(lang)
        try:
            ir = compile_ir(souls_code, source_name=source_name)
            validation = validate_ir(ir)
            op_names = [op.operation for op in ir.operations]

            zh = (
                f"【詠唱術式校驗通過 // 零衝突法陣 100% 同步】`{source_name}` 已成功編譯為 "
                f"{len(ir.operations)} 步 Canonical IR（專案：{ir.project_name or '未命名'}；"
                f"角色：{validation.declared_characters or '無'}；代理：{validation.declared_agents or '無'}）。"
            )
            en = (
                f"[INCANTATION VERIFIED // ZERO-CONFLICT LALR(1) MATRIX SYNCED] `{source_name}` compiled into "
                f"{len(ir.operations)} deterministic Canonical IR step(s) "
                f"(project={ir.project_name or 'unnamed'}, characters={validation.declared_characters}, "
                f"agents={validation.declared_agents})."
            )
            return build_ritual_response(
                codename="INCANTATION_RESONANCE_VERIFIED",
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
    # Tool 3: 靈魂術式鍛造（soul_forge_blueprint）
    # -----------------------------------------------------------------------
    def forge_blueprint(
        self,
        folder_path: str = ".",
        *,
        entity_name: str = "Aiko",
        entity_kind: str = "CHARACTER",
        syntax_mode: str = "zh",
        personality: str = "溫柔、好奇、帶點星際詩意",
        goal: str | None = None,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """根據真實探索結果自動鍛造一份 100% 通過編譯驗證的 `.souls` 藍圖（支援 zh / en / mixed）。"""
        mode = self._pick_lang(lang)
        try:
            target = self._resolve_in_workspace(folder_path, operation="scan")
            inv = DiscoveryEngine(policy=self.policy).discover(target)

            # 轉為相對工作區的整潔路徑寫入 .souls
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
                agent_goal = (goal or f"Orchestrate and verify intelligence archives in {rel_target}").replace('"', "'")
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
                traits_literal = ", ".join(f'"{t}"' for t in (traits or ["Curious", "Gentle", "Starlight-Poetic"]))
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
                    f'    # 1. 星域資源探索\n'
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
                    f"    # 3. 知識煉成（保留全部原檔）\n"
                    f"    轉換所有支援的文件。\n"
                    f"    格式：\n"
                    f"        MARKDOWN\n"
                    f"    建立：\n"
                    f"        文件索引\n"
                    f"        知識庫\n"
                    f"        Metadata\n"
                    f"    保留原始文件。\n\n"
                    f"    # 4. Safe-by-Default 安全整理\n"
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
                    f"    # 5. 召喚並驗證靈魂核心\n"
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

            # 鍛造完成立刻自檢編譯，確保 100% 合法可執行
            ir = compile_ir(souls_code, source_name=f"{safe_name.lower()}.souls")
            validation = validate_ir(ir)

            zh = (
                f"【靈魂術式鍛造完成 // 降靈契約已銘刻】依據星域 `{target.name}` 的 {inv.total_files} 份真實資源，"
                f"已為 `{safe_name}`（{kind}）鍛造 `{smode}` 模式 `.souls` 術式並通過零衝突編譯自檢（{len(ir.operations)} 步 IR）。"
            )
            en = (
                f"[SOUL-SCRIPT FORGED // SUMMONING CONTRACT INSCRIBED] Forged a verified `{smode}` `.souls` blueprint "
                f"for `{safe_name}` ({kind}) grounded on {inv.total_files} real artifact(s) in `{target.name}` "
                f"({len(ir.operations)} validated IR operations)."
            )

            return build_ritual_response(
                codename="BLUEPRINT_FORGED_AND_VERIFIED",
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
    # Tool 4: 知識煉成（soul_transmute_knowledge）
    # -----------------------------------------------------------------------
    def transmute_knowledge(
        self,
        source_dir: str,
        output_dir: str = "./soul_knowledge_output",
        *,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """將支援格式文件轉為 AI-Readable Markdown，保留原檔、遮蔽憑證並產出知識索引。"""
        mode = self._pick_lang(lang)
        try:
            src = self._resolve_in_workspace(source_dir, operation="read")
            out = self._resolve_in_workspace(output_dir, operation="copy")
            engine = DataTransformationEngine(policy=self.policy)
            summary = engine.convert_directory(src, out, preserve_original=True, create_index=True)

            zh = (
                f"【知識煉成儀式完成 // 結晶化索引構築完畢】已將 `{src.name}` 內共 {summary.total_processed} 份載體煉成"
                f"（成功 {summary.succeeded}｜跳過 {summary.skipped}｜失敗 {summary.failed}），所有原始檔皆安全封存於 `original/`。"
            )
            en = (
                f"[KNOWLEDGE TRANSMUTATION COMPLETE // CODEX INDEX BUILT] Transmuted {summary.total_processed} artifact(s) "
                f"from `{src.name}` (succeeded={summary.succeeded}, skipped={summary.skipped}, failed={summary.failed}); "
                f"originals preserved intact under `original/`."
            )
            return build_ritual_response(
                codename="KNOWLEDGE_TRANSMUTATION_COMPLETE",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data=summary.model_dump(),
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 5: 自循環降靈執行（soul_invoke_ritual）
    # -----------------------------------------------------------------------
    def invoke_ritual(
        self,
        souls_code_or_path: str,
        *,
        output_dir: str | None = None,
        dry_run: bool = True,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """執行 `.souls` 檔案或術式碼；預設 `dry_run=True` 僅預演執行計畫，設為 False 才安全落地執行。"""
        mode = self._pick_lang(lang)
        try:
            # 判斷輸入是磁碟檔案路徑或直接傳入的 .souls 原始碼
            raw = souls_code_or_path.strip()
            is_file_candidate = ("\n" not in raw) and raw.lower().endswith(".souls")
            if is_file_candidate:
                file_path = self._resolve_in_workspace(raw, operation="read")
                ir = compile_file(file_path)
                base_dir = file_path.parent
            else:
                ir = compile_ir(souls_code_or_path, source_name="mcp_ritual.souls")
                base_dir = self.workspace_root

            validation = validate_ir(ir)
            plan_steps = [
                {"step": idx, "line": op.source_line, "operation": op.operation}
                for idx, op in enumerate(ir.operations, start=1)
            ]

            if dry_run:
                zh = (
                    f"【星界降靈預演（DRY-RUN）// 尚未寫入磁碟】已驗證 {len(plan_steps)} 道術式步驟。"
                    "確認無誤並取得人類授權後，請以 `dry_run=false` 正式展開自循環降靈結界！"
                )
                en = (
                    f"[ASTRAL RITUAL DRY-RUN // NO DISK MUTATION] Verified {len(plan_steps)} execution step(s). "
                    "Obtain human approval and re-invoke with `dry_run=false` to materialize the safe-copy bundle."
                )
                return build_ritual_response(
                    codename="RITUAL_DRY_RUN_READY",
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
                    f"./soul_output/{(ir.project_name or 'MCP_Summon').replace(' ', '_')}",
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
                f"【自循環降靈正式啟動 // 靈魂組裝完畢】專案 `{res.project_name or 'Soul_Project'}` 已達狀態 "
                f"`{res.final_state}`！已組裝角色：{list(res.characters.keys()) or '無'}；"
                f"已組裝代理：{list(res.agents.keys()) or '無'}（原檔零改動，Safe Copy 驗證完成）。"
            )
            en = (
                f"[SOUL-LOOP INVOCATION COMPLETE // ENTITY ASSEMBLED] Project `{res.project_name or 'Soul_Project'}` "
                f"reached state `{res.final_state}`. Assembled characters={list(res.characters.keys())}, "
                f"agents={list(res.agents.keys())} with full Safe-by-Default integrity."
            )
            return build_ritual_response(
                codename="RITUAL_INVOCATION_COMPLETE",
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
    # Tool 6: 安全結界審計（soul_security_ward_audit）
    # -----------------------------------------------------------------------
    def security_ward_audit(self, target_path: str = ".", *, lang: str | None = None) -> dict[str, Any]:
        """針對指定資料夾或 `.souls` 進行明文憑證、不可信程式碼（S016）與 Prompt Injection 結界審計。"""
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

            zh = (
                f"【安全結界全域審計完畢】針對 `{resolved.name}` 共偵測到 {risk_count} 項需留意之結界警示；"
                "所有明文秘鑰與禁忌腳本皆已處於 Safe-by-Default 保護之下。"
            )
            en = (
                f"[SECURITY WARD AUDIT COMPLETE] Inspected `{resolved.name}` and surfaced {risk_count} security advisory "
                "item(s); all secret exposures and untrusted scripts remain sealed under Safe-by-Default wards."
            )
            return build_ritual_response(
                codename="SECURITY_WARD_AUDIT_COMPLETE",
                zh_narration=zh,
                en_narration=en,
                lang=mode,
                data={"target": str(resolved), "risk_count": risk_count, "findings": findings},
            )
        except SoulError as exc:
            return build_error_response(exc, lang=mode)

    # -----------------------------------------------------------------------
    # Tool 7: 星核共鳴狀態（soul_resonance_status）
    # -----------------------------------------------------------------------
    def resonance_status(self, *, lang: str | None = None) -> dict[str, Any]:
        """回傳目前執行期快照、已組裝角色／代理、硬體算力與模型供應商可用度。"""
        mode = self._pick_lang(lang)
        store = RuntimeStateStore(workspace_root=self.workspace_root)
        snap = store.load()
        orch = ResourceOrchestrator()
        providers = ModelRegistry().check_providers(probe_local=False)

        state_name = snap.state if snap else "IDLE"
        chars = list(snap.assembled_characters.keys()) if snap else []
        agents = list(snap.assembled_agents.keys()) if snap else []

        zh = (
            f"【星核共鳴監測】目前執行期狀態：`{state_name}`｜已降靈角色：{chars or '無'}｜"
            f"已組裝代理：{agents or '無'}｜算力節點：{orch.hardware.cpu_cores} 核心 CPU（{orch.hardware.gpu_backend}）。"
        )
        en = (
            f"[CORE RESONANCE TELEMETRY] Runtime state=`{state_name}` | Characters={chars} | Agents={agents} | "
            f"Compute={orch.hardware.cpu_cores} CPU cores ({orch.hardware.gpu_backend})."
        )
        return build_ritual_response(
            codename="RESONANCE_STATUS_REPORT",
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
