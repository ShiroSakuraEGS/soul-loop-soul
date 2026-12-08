"""Soul Loop Soul — 資料夾自適應專案管理器（Workspace Manager）。

提供 `soul open <folder>` 核心能力：
1. 偵測指定資料夾是否已有 `.souls` 專案檔。
2. 若無 `.souls`：自動探索、自動轉檔（Markdown + 索引）、安全分類（Safe Copy）、
   自適應生成 v0.1 風格之 `.souls` 並組裝 `.soul_package`。
3. 若已有 `.souls`：提供解析摘要、執行、引導式修改（自動驗證語法與語義）與安全刪除
   （僅刪除 Soul 產物，絕不刪除使用者原始檔案）。
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from soul_lang.core_api import FolderToSoulResult, SoulCoreAPI
from soul_lang.discovery.models import DiscoveryInventory, ResourceCategory
from soul_lang.entities.schemas import (
    CreationMode,
    CreationRequest,
    DeploymentTarget,
    EntityType,
    UserReviewOverride,
)
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language.ir import (
    CharacterDefineOp,
    CreateSoulOp,
    CreationModeOp,
    DeployOp,
    HarnessConfigOp,
    SecurityProfileOp,
    UserGoalOp,
)
from soul_lang.language.parser import compile_file, compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.organize.models import OrganizationResult
from soul_lang.organize.organizer import ResourceOrganizer
from soul_lang.organize.reporter import generate_resource_report
from soul_lang.transform.converter import DataTransformationEngine
from soul_lang.transform.models import ConversionSummary

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


class AdaptiveCreateResult(BaseModel):
    """自適應建立 Soul 專案的完整結果。"""

    workspace: str
    souls_file: str
    package_dir: str
    language: str
    conversion: ConversionSummary
    organization: OrganizationResult
    resource_report_path: str
    folder_result: FolderToSoulResult


class SoulsEditableProfile(BaseModel):
    """從既有 `.souls` 解析出的可引導修改設定摘要。"""

    souls_path: str
    project_name: str
    source_folder: str
    mode: str = "AUTO"
    goal: str = ""
    character_name: str = "Soul_Assistant"
    role: str = "Knowledge-Grounded AI Character"
    traits: list[str] = Field(default_factory=lambda: ["理性清晰", "友善協作"])
    speaking_style: str = "清晰自然、條理分明"
    language: str = "繁體中文"
    deploy_target: str = "LOCAL"
    file_access: str = "READ_ONLY"
    external_tools: str = "REQUIRE_APPROVAL"
    code_execution: str = "DISABLED"
    vibe_html: bool = True
    html_preview: bool = True
    image_gen: bool = True
    image_provider: str = "FLUX"
    behavior_mode: str = "CHARACTER"
    syntax_mode: str = "zh"
    categories: list[str] = Field(default_factory=list)


def find_souls_files(folder: str | Path) -> list[Path]:
    """掃描指定資料夾根目錄與 `.soul_package/` 內所有 `.souls` 檔案。"""
    root = Path(folder).resolve()
    if not root.exists() or not root.is_dir():
        raise SoulError(
            SoulErrorCode.S001,
            reason=f"找不到目標資料夾：`{root}`。",
            location="workspace_manager.find_souls_files",
            resource=str(root),
        )

    found: list[Path] = []
    # 優先列出資料夾根目錄的 `.souls`
    for p in sorted(root.glob("*.souls")):
        if p.is_file():
            found.append(p)
    # 其次檢查 `.soul_package/` 內的 `.souls`
    pkg_dir = root / ".soul_package"
    if pkg_dir.is_dir():
        for p in sorted(pkg_dir.glob("*.souls")):
            if p.is_file():
                found.append(p)
    return found


def detect_workspace_language(inventory: DiscoveryInventory, folder: Path) -> str:
    """根據資料夾名稱、檔名與轉換後片段自動偵測主要語言（避免中文資料夾誤判為英文）。"""
    sample_texts = [folder.name] + [r.relative_path for r in inventory.resources[:30]]
    combined = " ".join(sample_texts)
    if _CJK_RE.search(combined):
        return "繁體中文"
    return "English"


def _build_adaptive_souls_code(
    profile: SoulsEditableProfile,
) -> str:
    """透過 Canonical IR 與 `emit_ir()` 單一出口生成融合轉檔分類與智慧建角的 `.souls` 程式碼（支援 zh / en / elvish）。"""
    from soul_lang.language.ir import (
        AgentDefineOp,
        AnalyzeOp,
        AssembleOp,
        CharacterDefineOp,
        ConvertOp,
        CreateSoulOp,
        CreationModeOp,
        DeployOp,
        GenerateReportOp,
        HarnessConfigOp,
        IdentifyOp,
        InterpretOp,
        ModelDefineOp,
        OpenChatOp,
        OrganizeOp,
        ReviewPolicyOp,
        SecurityProfileOp,
        SoulIR,
        UserGoalOp,
        VerifyOp,
    )
    from soul_lang.language.transpiler import Dialect, emit_ir

    folder_str = Path(profile.source_folder).as_posix()
    cats = profile.categories or [
        "SYSTEM_PROMPT",
        "MODEL",
        "API",
        "MCP",
        "CHARACTER",
        "KNOWLEDGE",
        "MEMORY",
        "TOOLS",
    ]
    goal_escaped = (profile.goal or f"建立熟悉「{Path(folder_str).name}」資料夾內容的 AI 角色").replace('"', "'")
    traits = profile.traits or (["理性清晰", "友善協作"] if profile.syntax_mode.lower() == "zh" else ["Analytical", "Helpful"])
    style_escaped = (profile.speaking_style or "清晰自然、附出處引用").replace('"', "'")

    ir = SoulIR(
        project_name=profile.project_name,
        operations=[
            CreateSoulOp(source_folder=folder_str),
            CreationModeOp(mode=profile.mode.upper()),
            UserGoalOp(goal=goal_escaped),
            IdentifyOp(
                targets=[
                    "LANGUAGE_MODEL",
                    "API",
                    "MCP_SERVER",
                    "SYSTEM_PROMPT",
                    "CHARACTER_PROFILE",
                    "KNOWLEDGE",
                    "MEMORY",
                ]
            ),
            AnalyzeOp(mode="RELATIONSHIPS"),
            GenerateReportOp(report_type="RESOURCE_REPORT"),
            ConvertOp(
                target="ALL_SUPPORTED",
                output_format="MARKDOWN",
                create_artifacts=["DOCUMENT_INDEX", "KNOWLEDGE_BASE", "METADATA"],
                preserve_original=True,
            ),
            OrganizeOp(categories=list(cats), unknown_target="./unclassified", safe_copy_only=True),
            InterpretOp(dimensions=["IDENTITY", "PERSONALITY", "KNOWLEDGE", "CAPABILITIES", "RELATIONSHIPS"]),
            ReviewPolicyOp(require_user_confirmation=True, show_evidence=True, allow_override=True),
            CharacterDefineOp(
                name=profile.character_name,
                identity={"type": profile.role},
                personality={"traits": list(traits), "speaking_style": style_escaped},
                language=profile.language,
                memory={"enabled": True, "type": "PERSISTENT"},
                use_discovered=["KNOWLEDGE", "MEMORY"],
            ),
            AgentDefineOp(name="DEFAULT_AGENT", permissions={"enabled": False, "autonomy": "SUPERVISED"}),
            ModelDefineOp(name="DEFAULT_MODEL", provider="AUTO", selection={"fallback": True}),
            DeployOp(target=profile.deploy_target.upper(), options={"offline_capable": True}),
            SecurityProfileOp(
                file_access=profile.file_access.upper(),
                external_tools=profile.external_tools.upper(),
                code_execution=profile.code_execution.upper(),
            ),
            HarnessConfigOp(
                vibe_html=profile.vibe_html,
                html_preview=profile.html_preview,
                image_gen=profile.image_gen,
                image_provider=profile.image_provider.upper(),
                behavior_mode=profile.behavior_mode.upper(),
            ),
            AssembleOp(target_type="SOUL"),
            VerifyOp(target="SOUL"),
            VerifyOp(target="KNOWLEDGE_BASE"),
            OpenChatOp(target=profile.character_name),
        ],
    )
    low_mode = profile.syntax_mode.lower()
    dialect: Dialect = low_mode if low_mode in ("zh", "en", "elvish") else "en"  # type: ignore[assignment]
    return emit_ir(ir, dialect=dialect)


def adaptive_create_soul(
    folder: str | Path,
    *,
    syntax_mode: str = "zh",
    entity_type: str = "character",
    goal: str | None = None,
    name: str | None = None,
    deploy_target: str = "local",
    approve: bool = False,
) -> AdaptiveCreateResult:
    """在沒有 `.souls` 的資料夾中，自適應完成探索、自動轉檔、安全分類與建角組裝。

    - `entity_type="character"`：AI 角色模式，自動依資料夾風格隨機生成性格、外貌與角色 System Prompt。
    - `entity_type="agent"`：AI Agent 模式，聚焦任務與工具執行，不生成外貌人設。
    """
    ws = Path(folder).resolve()
    if not ws.exists() or not ws.is_dir():
        raise SoulError(
            SoulErrorCode.S001,
            reason=f"找不到目標資料夾：`{ws}`。",
            location="workspace_manager.adaptive_create_soul",
            resource=str(ws),
        )

    pkg_dir = ws / ".soul_package"
    api = SoulCoreAPI()

    # 1. 探索與自動語言偵測
    inventory = api.discover(ws)
    detected_lang = detect_workspace_language(inventory, ws)

    # 2. 自動轉檔（PDF/DOCX/TXT/CSV/JSON -> Markdown + 文件索引 + Metadata，保留原始檔）
    converter = DataTransformationEngine()
    conversion = converter.convert_directory(
        ws,
        pkg_dir / "knowledge",
        preserve_original=True,
        create_index=True,
    )

    # 3. 安全分類整理（Safe Copy Only，不動原始檔）並產出資源報告
    organizer = ResourceOrganizer()
    organization = organizer.organize(inventory, pkg_dir / "organized")
    report_path = generate_resource_report(inventory, pkg_dir / "resource_report.md")

    # 4. 依偵測到的資源類別、語言與實體類型（AI 角色 / AI Agent），建立完整實體封裝
    mode = CreationMode.GOAL_DRIVEN if goal else CreationMode.AUTO
    dtarget = DeploymentTarget(deploy_target.lower())
    etype = EntityType(entity_type.lower())
    clean_name = name or re.sub(r"\s+", "_", ws.name) + ("_Agent" if etype == EntityType.AGENT else "_Soul")
    override = UserReviewOverride(
        name=clean_name,
        language=detected_lang,
        confirmed=True,
    )

    req = CreationRequest(
        workspace=str(ws),
        mode=mode,
        user_goal=goal,
        preferred_entity_type=etype,
        preferred_name=clean_name,
        deployment_target=dtarget,
        syntax_mode=syntax_mode.lower(),
    )
    folder_result = api.create_soul(
        req,
        output_dir=pkg_dir,
        user_override=override,
        auto_assemble=True,
        auto_deploy=False,
        approved_by_user=approve,
    )

    # 5. 自適應生成整合 v0.1（轉檔＋分類）與 v0.2（推導＋審閱＋部署＋安全）的 `main.souls`
    detected_cats = sorted(
        {
            r.category.value
            for r in inventory.resources
            if r.category != ResourceCategory.UNKNOWN
        }
    )
    ent = folder_result.entity
    profile = SoulsEditableProfile(
        souls_path=str(ws / "main.souls"),
        project_name=ent.name,
        source_folder=str(ws),
        mode=mode.value.upper(),
        goal=goal or f"成為熟悉「{ws.name}」資料夾知識與文件的 AI 角色",
        character_name=ent.name,
        role=ent.identity.role,
        traits=ent.identity.personality.traits or ["理性清晰", "友善協作"],
        speaking_style="、".join(ent.identity.personality.speaking_style) or "清晰自然、附來源引用",
        language=detected_lang,
        deploy_target=dtarget.value.upper(),
        behavior_mode="AGENT" if etype == EntityType.AGENT else "CHARACTER",
        syntax_mode=syntax_mode.lower(),
        categories=detected_cats,
    )
    adaptive_code = _build_adaptive_souls_code(profile)

    # 驗證生成的 `.souls` 100% 合法無誤
    compiled = compile_ir(adaptive_code, source_name=str(ws / "main.souls"))
    validate_ir(compiled)

    # 寫入資料夾根目錄 `main.souls` 並同步至 `.soul_package/main.souls`
    root_souls = ws / "main.souls"
    root_souls.write_text(adaptive_code, encoding="utf-8")
    pkg_souls = pkg_dir / "main.souls"
    if pkg_dir.exists():
        pkg_souls.write_text(adaptive_code, encoding="utf-8")

    return AdaptiveCreateResult(
        workspace=str(ws),
        souls_file=str(root_souls),
        package_dir=str(pkg_dir),
        language=detected_lang,
        conversion=conversion,
        organization=organization,
        resource_report_path=str(report_path),
        folder_result=folder_result,
    )


def extract_souls_profile(souls_path: str | Path) -> SoulsEditableProfile:
    """解析既有 `.souls` 檔案，萃取可供引導式修改的結構化欄位。"""
    p = Path(souls_path).resolve()
    raw_text = p.read_text(encoding="utf-8")
    ir = compile_file(p)

    # 判斷原始檔偏向中文或英文風格
    syntax_mode = "zh" if _CJK_RE.search(raw_text) else "en"
    profile = SoulsEditableProfile(
        souls_path=str(p),
        project_name=ir.project_name or p.parent.name,
        source_folder=str(p.parent),
        syntax_mode=syntax_mode,
    )

    for op in ir.operations:
        if isinstance(op, CreateSoulOp):
            profile.source_folder = op.source_folder
        elif isinstance(op, CreationModeOp):
            profile.mode = op.mode.upper()
        elif isinstance(op, UserGoalOp):
            profile.goal = op.goal
        elif isinstance(op, CharacterDefineOp):
            profile.character_name = op.name
            if op.identity.get("type"):
                profile.role = str(op.identity["type"])
            if op.language:
                profile.language = op.language
            traits = op.personality.get("traits")
            if isinstance(traits, list) and traits:
                profile.traits = [str(t) for t in traits]
            if op.personality.get("speaking_style"):
                profile.speaking_style = str(op.personality["speaking_style"])
        elif isinstance(op, DeployOp):
            profile.deploy_target = op.target.upper()
        elif isinstance(op, SecurityProfileOp):
            profile.file_access = op.file_access.upper()
            profile.external_tools = op.external_tools.upper()
            profile.code_execution = op.code_execution.upper()
        elif isinstance(op, HarnessConfigOp):
            profile.vibe_html = bool(op.vibe_html)
            profile.html_preview = bool(op.html_preview)
            profile.image_gen = bool(op.image_gen)
            profile.image_provider = op.image_provider.upper()
            profile.behavior_mode = op.behavior_mode.upper()

    return profile


def save_guided_souls_profile(
    profile: SoulsEditableProfile,
    *,
    sync_package: bool = True,
) -> Path:
    """將引導式修改後的設定重新生成為 v0.1 風格 `.souls`，通過編譯與安全驗證後寫回磁碟。"""
    code = _build_adaptive_souls_code(profile)
    target_path = Path(profile.souls_path).resolve()

    # 強制先編譯與靜態語義檢查，確保寫入的檔案 100% 合法且不違反安全紅線
    ir = compile_ir(code, source_name=str(target_path))
    validate_ir(ir)

    target_path.write_text(code, encoding="utf-8")

    # 若同資料夾有 `.soul_package/main.souls`，同步保持一致
    if sync_package:
        ws_root = target_path.parent
        if ws_root.name == ".soul_package":
            root_copy = ws_root.parent / "main.souls"
            if root_copy.exists():
                root_copy.write_text(code, encoding="utf-8")
        else:
            pkg_copy = ws_root / ".soul_package" / "main.souls"
            if pkg_copy.parent.is_dir():
                pkg_copy.write_text(code, encoding="utf-8")

    return target_path


def list_soul_project_artifacts(folder: str | Path) -> list[Path]:
    """列出資料夾內所有由 Soul 產生的專案檔案與目錄（嚴格排除使用者原始檔案）。"""
    root = Path(folder).resolve()
    artifacts: list[Path] = []
    if not root.exists() or not root.is_dir():
        return artifacts

    # 根目錄下的 .souls 檔與 project.soul.yaml
    for p in sorted(root.glob("*.souls")):
        if p.is_file():
            artifacts.append(p)
    proj_yaml = root / "project.soul.yaml"
    if proj_yaml.is_file():
        artifacts.append(proj_yaml)

    # Soul 專屬輸出目錄
    for dirname in (".soul_package", "soul_output", ".soul_runtime"):
        d = root / dirname
        if d.exists() and d.is_dir():
            artifacts.append(d)

    return artifacts


def delete_soul_project(folder: str | Path) -> list[Path]:
    """安全刪除資料夾內的 Soul 專案產物（保留所有使用者原始檔案）。"""
    artifacts = list_soul_project_artifacts(folder)
    removed: list[Path] = []
    for item in artifacts:
        if item.is_dir():
            shutil.rmtree(item)
            removed.append(item)
        elif item.is_file():
            item.unlink()
            removed.append(item)
    return removed
