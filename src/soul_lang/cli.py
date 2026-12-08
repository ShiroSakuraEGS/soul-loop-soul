"""Soul Loop Soul 0.2 命令列介面（`soul` CLI，規格書第 22.1 節）。

支援命令：
- `soul open`      指定資料夾自適應入口（無 `.souls` 自動建立＋轉檔＋分類；有則選運行／引導修改／安全刪除）
- `soul web`       啟動內建網頁對話介面與 REST API（可直接使用 GEMINI_API_KEY / OPENAI_API_KEY）
- `soul create`    Folder-to-Soul 建角管線
- `soul init`      建立標準專案目錄結構與範本
- `soul parse`     解析 `.souls` 檔案並檢視 Canonical IR
- `soul discover`  探索資料夾並識別 AI 資源與關聯
- `soul convert`   轉換多格式知識文件為 AI-Readable Markdown 與索引
- `soul assemble`  編譯並組裝 AI Character / Agent 規格包
- `soul run`       完整執行 `.souls` 程式
- `soul chat`      開啟內建互動終端聊天介面（若缺少必要設定則誠實回報缺件）
- `soul deploy`    部署或檢查 Local / Cloud / Device 相容性
- `soul status`    查看目前 Runtime 狀態與硬體資源
- `soul stop`      安全停止 Runtime 狀態
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Optional

import typer
import yaml
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# 確保在非 UTF-8 語系的 Windows 主控台（如英文 Windows cp1252）也能安全輸出繁體中文與表格框線
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

from soul_lang import __version__
from soul_lang.cli_theme import (
    arcane_panel,
    arcane_rule,
    arcane_status,
    arcane_table,
    render_soul_banner,
    soul_console,
)
from soul_lang.core_api import SoulCoreAPI
from soul_lang.discovery.engine import DiscoveryEngine
from soul_lang.entities.schemas import CreationMode, CreationRequest, DeploymentTarget, EntityType
from soul_lang.errors import SoulError
from soul_lang.language.parser import compile_file
from soul_lang.language.semantic import validate_ir
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.organize.reporter import generate_resource_report
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.runtime.executor import SoulRuntime
from soul_lang.runtime.orchestrator import ResourceOrchestrator
from soul_lang.runtime.state_store import RuntimeStateStore
from soul_lang.transform.converter import DataTransformationEngine
from soul_lang.workspace_manager import (
    SoulsEditableProfile,
    adaptive_create_soul,
    delete_soul_project,
    extract_souls_profile,
    find_souls_files,
    list_soul_project_artifacts,
    save_guided_souls_profile,
)

app = typer.Typer(
    name="soul",
    help="✦ Soul Loop Soul（自循環降靈）— 讓創造力擁有靈魂，讓智能擁有可能。",
    no_args_is_help=True,
)
key_app = typer.Typer(
    name="key",
    help="[0.3.2] 秘鑰封印庫 — 以 AES-256-GCM 加密保管 API 金鑰（不入專案資料夾、不進瀏覽器）。",
    no_args_is_help=True,
)
app.add_typer(key_app, name="key")
console = soul_console


@app.callback()
def _cli_entry(ctx: typer.Context) -> None:
    """啟動任何子指令前（非 `--json` 與非 `version`），顯示精簡版星穹降靈光束標頭。"""
    if "--json" in sys.argv or "--help" in sys.argv or "-h" in sys.argv:
        return
    if ctx.invoked_subcommand and ctx.invoked_subcommand not in ("version", "mcp"):
        render_soul_banner(__version__, compact=True)


def _handle_soul_error(exc: SoulError) -> None:
    """以科幻×奇幻警示光框呈現標準 S001–S016 錯誤資訊並以非零結束碼離開。"""
    console.print(arcane_panel(exc.detail.format_human(), title=f"Soul 錯誤 {exc.code.value}", tone="crimson"))
    raise typer.Exit(code=1)


@app.command("version")
def cmd_version() -> None:
    """顯示 Soul Loop Soul 科幻×奇幻啟動橫幅與版本資訊。"""
    render_soul_banner(__version__, compact=False)
    console.print(f"[soul.cyan]✦ Soul Loop Soul（自循環降靈）[/soul.cyan] [soul.gold]v{__version__}[/soul.gold]")
    console.print("[soul.dim]  讓創造力擁有靈魂，讓智能擁有可能。 · Giving Creativity a Soul. Giving Intelligence Possibilities.[/soul.dim]")


@app.command("init")
def cmd_init(
    project_dir: Path = typer.Argument(Path("./My_Soul_Project"), help="要建立的專案資料夾路徑"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="專案名稱（預設取資料夾名稱）"),
) -> None:
    """建立符合規格書第 5.3 節標準結構的 Soul Loop Soul 專案。"""
    root = project_dir.resolve()
    proj_name = name or root.name

    subdirs = [
        "characters/persona",
        "characters/relationships",
        "agents",
        "models",
        "tools/api",
        "tools/mcp",
        "memory/short_term",
        "memory/long_term",
        "knowledge/original",
        "knowledge/converted",
        "knowledge/index",
        "workflows",
        "runtime",
        "logs",
        "reports",
        "unclassified",
    ]
    for sub in subdirs:
        (root / sub).mkdir(parents=True, exist_ok=True)

    # 建立預設 main.souls
    main_souls = root / "main.souls"
    if not main_souls.exists():
        main_souls.write_text(
            f'''PROJECT "{proj_name}"

    # 1. 探索專案內既有資源
    探索 "./"

    識別：
        所有語言模型
        所有 API
        所有 MCP Server
        所有 System Prompt
        所有角色設定
        所有知識文件
        所有記憶資料

    # 2. 產生資源報告與安全整理
    分析所有資源的用途及關係。
    建立資源報告。

    # 3. 召喚並驗證角色
    召喚角色 "Aiko"

    設定：
        身份 = "AI Virtual Character"
        性格 = "溫柔、好奇、偶爾毒舌"
        語言 = "繁體中文"

    驗證角色設定。
    開啟角色 "Aiko" 的聊天介面。

END
''',
            encoding="utf-8",
        )

    # 建立 project.soul.yaml 與基礎配置檔
    proj_yaml = root / "project.soul.yaml"
    if not proj_yaml.exists():
        proj_yaml.write_text(
            yaml.safe_dump(
                {
                    "project_name": proj_name,
                    "soul_version": __version__,
                    "default_language": "Traditional Chinese",
                    "safety_policy": {"safe_copy_only": True, "sandbox_untrusted_code": True},
                },
                allow_unicode=True,
                sort_keys=False,
            ),
            encoding="utf-8",
        )

    runtime_cfg = root / "runtime" / "runtime_config.yaml"
    if not runtime_cfg.exists():
        runtime_cfg.write_text(
            yaml.safe_dump(
                {
                    "loop": {"max_cycles": 5, "max_errors": 3, "max_seconds": 300},
                    "resource": {"cpu": "AUTO", "gpu": "AUTO", "strategy": "BALANCED"},
                },
                allow_unicode=True,
                sort_keys=False,
            ),
            encoding="utf-8",
        )

    console.print(Panel(f"已成功初始化專案：`{root}`\n入口檔案：`{main_souls}`", title="soul init", border_style="green"))


@app.command("parse")
def cmd_parse(
    file: Path = typer.Argument(..., help="要解析的 `.souls` 檔案路徑"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出 Canonical IR"),
) -> None:
    """解析 `.souls` 程式、執行靜態語義檢查並輸出 Canonical IR。"""
    try:
        ir = compile_file(file)
        val = validate_ir(ir)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if as_json:
        console.print_json(json.dumps(ir.model_dump(), ensure_ascii=False))
        return

    table = Table(title=f"Canonical IR — {ir.project_name or file.name}")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("原行號", justify="right")
    table.add_column("Operation", style="bold green")
    table.add_column("關鍵參數")

    for idx, op in enumerate(ir.operations, start=1):
        d = op.model_dump(exclude={"operation", "source_line"})
        summary = ", ".join(f"{k}={v}" for k, v in d.items() if v not in (None, [], {}, ""))
        table.add_row(str(idx), str(op.source_line), op.operation, summary[:120])

    console.print(table)
    if val.warnings:
        for w in val.warnings:
            console.print(f"[yellow]警告：[/yellow]{w}")


@app.command("discover")
def cmd_discover(
    folder: Path = typer.Argument(..., help="要探索的目標資料夾"),
    report: Optional[Path] = typer.Option(None, "--report", "-r", help="輸出資源報告 Markdown 路徑"),
    enable_llm: bool = typer.Option(False, "--llm", help="啟用可選 LLM 語義分析（僅針對低可信度檔案）"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出探索清單"),
) -> None:
    """對指定資料夾執行唯讀四層混合資源探索與識別。"""
    try:
        adapter = ModelRegistry().select_adapter() if enable_llm else None
        engine = DiscoveryEngine(model_adapter=adapter)
        inv = engine.discover(folder, enable_llm=enable_llm)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if report is not None:
        generate_resource_report(inv, report)

    if as_json:
        console.print_json(json.dumps(inv.model_dump(), ensure_ascii=False))
        return

    table = Table(title=f"Soul 資源探索結果 — {inv.root_path}（共 {inv.total_files} 檔）")
    table.add_column("ID", style="cyan")
    table.add_column("相對路徑")
    table.add_column("格式")
    table.add_column("類別", style="bold green")
    table.add_column("信心度", justify="right")
    table.add_column("安全標記")

    for item in inv.resources:
        flags = []
        if item.has_secrets:
            flags.append("[red]SECRET[/red]")
        if item.untrusted_executable:
            flags.append("[yellow]UNTRUSTED_CODE[/yellow]")
        if item.prompt_injection_risk:
            flags.append("[red]INJECTION_RISK[/red]")
        table.add_row(
            item.resource_id,
            item.relative_path,
            item.detected_format,
            item.category.value,
            f"{item.confidence:.2f}",
            ", ".join(flags) if flags else "[green]SAFE[/green]",
        )

    console.print(table)
    console.print(f"推導跨資源關聯：[bold]{len(inv.relationships)}[/bold] 條｜重複檔案群組：[bold]{len(inv.duplicates)}[/bold] 組")
    if report is not None:
        console.print(f"[green]已輸出資源報告：[/green]`{report.resolve()}`")
    for w in inv.warnings:
        console.print(f"[yellow]提醒：[/yellow]{w}")


@app.command("convert")
def cmd_convert(
    source_dir: Path = typer.Argument(..., help="來源文件資料夾或單一檔案"),
    output_dir: Path = typer.Option(Path("./soul_knowledge_output"), "--output", "-o", help="轉換後輸出目錄"),
) -> None:
    """將支援格式文件轉換為 AI-Readable Markdown，保留原檔並產出索引與中繼資料。"""
    try:
        engine = DataTransformationEngine()
        summary = engine.convert_directory(source_dir, output_dir, preserve_original=True, create_index=True)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    console.print(
        Panel(
            f"來源：`{summary.source_root}`\n"
            f"輸出：`{summary.output_root}`\n"
            f"處理總數：{summary.total_processed}（成功 {summary.succeeded}｜跳過 {summary.skipped}｜失敗 {summary.failed}）\n"
            f"文件索引：`{summary.document_index_path}`\n"
            f"知識總覽：`{summary.knowledge_index_path}`",
            title="soul convert 完成",
            border_style="green",
        )
    )


@app.command("assemble")
def cmd_assemble(
    file: Path = typer.Argument(..., help="要組裝的 `.souls` 檔案"),
    output_dir: Optional[Path] = typer.Option(None, "--output", "-o", help="輸出專案目錄"),
    no_probe_local: bool = typer.Option(False, "--offline", help="純離線執行，不探測本地 Ollama 服務"),
) -> None:
    """解析、探索並組裝 `.souls` 中的 AI Character / Agent 規格包。"""
    try:
        ir = compile_file(file)
        runtime = SoulRuntime(probe_local_models=not no_probe_local)
        res = runtime.execute_ir(ir, output_dir=output_dir)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    console.print(
        Panel(
            f"專案：{res.project_name or file.stem}\n"
            f"輸出目錄：`{res.output_dir}`\n"
            f"已組裝角色：{list(res.characters.keys()) or '無'}\n"
            f"已組裝代理：{list(res.agents.keys()) or '無'}\n"
            f"最終狀態：{res.final_state}",
            title="soul assemble 完成",
            border_style="cyan",
        )
    )


@app.command("run")
def cmd_run(
    file: Path = typer.Argument(..., help="要執行的 `.souls` 主程式檔案"),
    output_dir: Optional[Path] = typer.Option(None, "--output", "-o", help="指定輸出目錄"),
    enable_llm: bool = typer.Option(False, "--llm", help="啟用可選 LLM 輔助語義識別"),
    no_probe_local: bool = typer.Option(False, "--offline", help="純離線執行，不探測本地 Ollama 服務"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出執行報告"),
) -> None:
    """完整執行 `.souls` 程式管線（探索 → 轉換 → 安全整理 → 組裝 → 連接檢查 → 驗證）。"""
    try:
        ir = compile_file(file)
        runtime = SoulRuntime(enable_llm=enable_llm, probe_local_models=not no_probe_local)
        res = runtime.execute_ir(ir, output_dir=output_dir)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if as_json:
        console.print_json(json.dumps(res.model_dump(), ensure_ascii=False))
        return

    console.print(Panel(f"專案：[bold]{res.project_name or file.name}[/bold]\n最終狀態：[cyan]{res.final_state}[/cyan]\n輸出目錄：`{res.output_dir}`", title="Soul Loop Soul Runtime", border_style="cyan"))

    for idx, line in enumerate(res.logs, start=1):
        console.print(f"  [dim]{idx:02d}.[/dim] {line}")

    if res.verifications:
        vtable = Table(title="驗證結果（VERIFY）")
        vtable.add_column("項目", style="bold")
        vtable.add_column("狀態")
        vtable.add_column("說明")
        for check in res.verifications:
            badge = "[green]PASS[/green]" if check.passed else "[yellow]MISSING[/yellow]"
            vtable.add_row(check.target, badge, check.detail)
        console.print(vtable)

    if res.chat_readiness and not res.chat_readiness["ready"]:
        missing_text = "\n".join(f"- {m}" for m in res.chat_readiness["missing_resources"])
        console.print(
            Panel(
                f"角色 `{res.chat_readiness['target']}` 尚未備妥即時對話所需的全部資源：\n{missing_text}\n\n"
                "提示：備妥 API Key 或啟動本機 Ollama 後，可執行 `soul chat "
                f"{res.chat_readiness['target']}` 開啟互動對話。",
                title="聊天介面就緒檢查（規格書 13.6）",
                border_style="yellow",
            )
        )


@app.command("chat")
def cmd_chat(
    target: str = typer.Argument(..., help="Entity Package 目錄（或含 .soul_package 的資料夾）或 v0.1 角色名稱"),
    offline_preview: bool = typer.Option(False, "--offline-preview", help="無模型連線時，改用離線知識檢索與記憶模式互動"),
    ask: Optional[str] = typer.Option(None, "--ask", "-q", help="直接送出單次提問並印出回應後結束（免進入互動迴圈）"),
    action_mode: str = typer.Option("chat", "--mode", "-m", help="三選一互動模式：chat（對話）| vibe（Vibe Coding HTML）| image（生圖）"),
    session_id: str = typer.Option("cli_session", "--session", help="對話工作階段 ID（寫入 SQLite 持久化記憶）"),
    auto_api: bool = typer.Option(
        True, "--auto-api/--no-auto-api", help="自動掃描資料夾內類似 API Key 的檔案並安全載入記憶體"
    ),
) -> None:
    """啟動內建終端互動聊天介面（支援 v0.2 Entity Package 與 v0.1 角色名稱）。"""
    # 優先判斷是否為 v0.2 Portable Soul Entity Package（含 entity.json 或其下有 .soul_package）
    candidate = Path(target)
    pkg_dir: Optional[Path] = None
    if (candidate / "entity.json").exists():
        pkg_dir = candidate.resolve()
    elif (candidate / ".soul_package" / "entity.json").exists():
        pkg_dir = (candidate / ".soul_package").resolve()

    if pkg_dir is not None:
        from soul_lang.security.secrets import auto_discover_and_bind_api_keys

        reg: Optional[ModelRegistry] = None
        if auto_api and not offline_preview:
            sm, detected_keys = auto_discover_and_bind_api_keys(pkg_dir)
            reg = ModelRegistry(secret_manager=sm)
            for k in detected_keys:
                console.print(
                    f"[green]已自動從 `{Path(k.source_file).name}` 載入 {k.env_var}（{k.masked_preview}，僅存於記憶體執行期）[/green]"
                )

        try:
            rt = SoulEntityRuntime.from_package(pkg_dir, model_registry=reg, probe_local_models=not offline_preview)
        except SoulError as exc:
            _handle_soul_error(exc)
            return

        adapter = (
            None
            if offline_preview
            else rt.model_registry.select_adapter(
                preferred_provider=rt.entity.model.provider or "AUTO",
                probe_local=True,
            )
        )
        if adapter is None and not offline_preview:
            console.print(
                Panel(
                    f"AI 實體「[bold]{rt.entity.name}[/bold]」已載入完成（知識片段：{len(rt.knowledge.chunks)} 條｜歷史記憶：{rt.memory.stats()['persistent_count']} 筆），\n"
                    "但目前環境尚未偵測到語言模型連線：\n"
                    "- 未設定 `GEMINI_API_KEY`（支援 Gemma 4 / Gemini 5 階備援）\n"
                    "- 未設定 `OPENAI_API_KEY`\n"
                    "- 本機未啟動 Ollama 服務\n\n"
                    "解決方式（二選一）：\n"
                    "1. 設定 API Key 後再執行：`$env:GEMINI_API_KEY=\"你的金鑰\"`\n"
                    f"2. 立即離線測試（含知識檢索與 SQLite 記憶）：`soul chat \"{pkg_dir}\" --offline-preview`",
                    title="尚未連接語言模型（可加 --offline-preview 立即體驗）",
                    border_style="yellow",
                )
            )
            raise typer.Exit(code=1)

        def _normalize_cli_action(raw: str) -> str:
            low = raw.strip().lower()
            if low in ("vibe", "vibe_html", "vibecoding", "html"):
                return "vibe_html"
            if low in ("image", "image_gen", "flux", "draw", "生圖"):
                return "image_gen"
            return "chat"

        action_labels = {
            "chat": "✦ 對話",
            "vibe_html": "◇ Vibe Coding",
            "image_gen": "◈ 生圖",
        }
        current_action = _normalize_cli_action(action_mode)

        def _print_turn_output(turn_res: Any) -> None:
            console.print(
                f"[bold magenta]{rt.entity.name} ({action_labels.get(turn_res.action_mode, '✦ 對話')}｜{turn_res.model or turn_res.mode}) > [/bold magenta]{turn_res.reply}"
            )
            for art in turn_res.artifacts:
                if art.get("status") == "ready" and art.get("file_path"):
                    console.print(f"[bold green]  ↳ 產物已輸出：{art['file_path']}[/bold green]")
                elif art.get("detail"):
                    console.print(f"[yellow]  ↳ {art['detail']}[/yellow]")
            if turn_res.citations:
                console.print(f"[dim]引用來源：{', '.join(dict.fromkeys(turn_res.citations))}[/dim]")

        model_label = adapter.provider_name if adapter else "OFFLINE_GROUNDED（本機知識檢索模式）"
        if ask:
            turn = rt.chat(
                ask,
                session_id=session_id,
                use_model=not offline_preview,
                action_mode=current_action,
            )
            _print_turn_output(turn)
            rt.stop()
            return

        console.print(
            Panel(
                f"實體名稱：[bold cyan]{rt.entity.name}[/bold cyan]（{rt.entity.entity_type.value}）\n"
                f"角色定位：{rt.entity.identity.role}\n"
                f"知識片段：{len(rt.knowledge.chunks)} 條｜已累積記憶：{rt.memory.stats()['persistent_count']} 筆（SQLite 持久化）\n"
                f"模型模式：{model_label}｜目前動作模式：[bold]{action_labels[current_action]}[/bold]\n"
                f"三選一切換指令：`/chat`（對話）｜`/vibe`（Vibe Coding HTML）｜`/image`（生圖）\n"
                f"其他指令：`/status` 查看狀態、`/exit` 或 `quit` 安全停止並保存記憶。",
                title="Soul Loop Soul 0.3 — 互動對話介面",
                border_style="green",
            )
        )

        while True:
            try:
                prompt_tag = action_labels[current_action]
                user_input = console.input(f"[bold cyan][{prompt_tag}] 你 > [/bold cyan]").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not user_input:
                continue
            low_in = user_input.lower()
            if low_in in {"/exit", "exit", "quit", "停止"}:
                break
            if low_in == "/status":
                console.print_json(json.dumps(rt.status(), ensure_ascii=False))
                continue
            if low_in in {"/chat", "/mode chat"}:
                current_action = "chat"
                console.print("[cyan]✦ 已切換為「對話」模式（三選一）。[/cyan]")
                continue
            if low_in in {"/vibe", "/vibecoding", "/mode vibe", "/mode vibe_html"}:
                if not rt.entity.harness.vibe_html:
                    console.print("[yellow]⛔ 此專案 `.souls` 已關閉 Vibe Coding HTML（維持目前模式）。[/yellow]")
                else:
                    current_action = "vibe_html"
                    console.print("[cyan]◇ 已切換為「Vibe Coding HTML」模式（三選一）。[/cyan]")
                continue
            if low_in in {"/image", "/flux", "/mode image", "/mode image_gen"}:
                if not rt.entity.harness.image_gen:
                    console.print("[yellow]⛔ 此專案 `.souls` 已關閉生圖能力（維持目前模式）。[/yellow]")
                else:
                    current_action = "image_gen"
                    console.print("[cyan]◈ 已切換為「Flux / Pollinations 生圖」模式（三選一）。[/cyan]")
                continue

            turn = rt.chat(
                user_input,
                session_id=session_id,
                use_model=not offline_preview,
                action_mode=current_action,
            )
            _print_turn_output(turn)

        rt.stop()
        console.print("[dim]已安全停止並將對話記憶寫入 memory/memory.sqlite。[/dim]")
        return

    # 向後相容 v0.1：依角色名稱載入 RuntimeStateStore
    name = target
    store = RuntimeStateStore()
    snap = store.load()
    if snap is None:
        console.print(
            Panel(
                "尚未偵測到已組裝的執行期狀態。請先執行 `soul run <file.souls>` 或 `soul assemble <file.souls>`。",
                title="S015 Chat Interface Failed",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)

    entity = snap.assembled_characters.get(name) or snap.assembled_agents.get(name)
    if entity is None:
        available = list(snap.assembled_characters.keys()) + list(snap.assembled_agents.keys())
        console.print(
            Panel(
                f"找不到已組裝的角色或代理 `{name}`。\n目前可用個體：{available or '無'}",
                title="S015 Chat Interface Failed",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)

    registry = ModelRegistry()
    adapter = registry.select_adapter(probe_local=True)

    if adapter is None and not offline_preview:
        console.print(
            Panel(
                f"角色 `{name}` 已完成結構組裝，但目前缺少可用的語言模型連線：\n"
                "- 未偵測到 `GEMINI_API_KEY` / `GOOGLE_API_KEY`\n"
                "- 未偵測到 `OPENAI_API_KEY`\n"
                "- 本機 Ollama 服務未啟動\n\n"
                "依規格書第 13.6 節原則，系統不會假裝角色已啟動對話。\n"
                "若僅想預覽角色設定與關聯資源，可加上 `--offline-preview`。",
                title="缺少必要模型資源",
                border_style="yellow",
            )
        )
        raise typer.Exit(code=1)

    model_label = adapter.provider_name if adapter else "OFFLINE_PREVIEW"
    console.print(
        Panel(
            f"角色：[bold cyan]{name}[/bold cyan]\n"
            f"語言：{entity.get('language', 'Traditional Chinese')}\n"
            f"模型供應商：{model_label}\n"
            f"輸入 `/exit` 或 `quit` 結束對話。",
            title="Soul Chat — 內建互動介面",
            border_style="green",
        )
    )

    system_prompt = (
        f"你是 AI 角色 {name}。身份：{entity.get('identity')}。性格：{entity.get('personality')}。"
        f"請一律使用 {entity.get('language', '繁體中文')} 自然回應。"
    )

    while True:
        try:
            user_input = console.input("[bold cyan]你 > [/bold cyan]").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input:
            continue
        if user_input.lower() in {"/exit", "exit", "quit", "停止"}:
            console.print("[dim]已結束 Soul Chat 互動。[/dim]")
            break

        if adapter is None:
            console.print(
                f"[bold magenta]{name} (預覽模式) > [/bold magenta]"
                f"已收到訊息「{user_input}」。目前未連接 LLM，已載入關聯資源：{entity.get('linked_resources', {})}"
            )
        else:
            try:
                reply = adapter.generate_text(user_input, system_prompt=system_prompt)
                console.print(f"[bold magenta]{name} ({reply.model}) > [/bold magenta]{reply.text}")
            except SoulError as exc:
                console.print(f"[red]{exc.detail.format_human()}[/red]")


@app.command("status")
def cmd_status() -> None:
    """檢查目前 Soul Runtime 狀態、已組裝個體與硬體運算資源。"""
    store = RuntimeStateStore()
    snap = store.load()
    orch = ResourceOrchestrator()

    if snap is None:
        console.print(
            Panel(
                f"狀態：IDLE（尚未執行過 `.souls` 專案）\n"
                f"作業系統：{orch.hardware.os_name}｜CPU 核心：{orch.hardware.cpu_cores}｜加速器：{orch.hardware.gpu_backend}",
                title="soul status",
                border_style="blue",
            )
        )
        return

    console.print(
        Panel(
            f"目前狀態：[bold cyan]{snap.state}[/bold cyan]\n"
            f"專案名稱：{snap.project_name or 'N/A'}\n"
            f"最後執行檔案：`{snap.source_file}`\n"
            f"輸出目錄：`{snap.output_dir}`\n"
            f"已組裝角色：{list(snap.assembled_characters.keys()) or '無'}\n"
            f"已組裝代理：{list(snap.assembled_agents.keys()) or '無'}\n"
            f"缺件提醒：{snap.missing_resources or '無'}\n"
            f"系統資源：{orch.hardware.os_name}｜CPU 核心：{orch.hardware.cpu_cores}｜加速器：{orch.hardware.gpu_backend}\n"
            f"更新時間：{snap.updated_at}",
            title="soul status",
            border_style="cyan",
        )
    )


@app.command("stop")
def cmd_stop() -> None:
    """安全送出停止指令、關閉執行中的 `--share` 臨時分享結界並將執行期狀態標記為 STOPPED。"""
    import os
    import signal
    import httpx

    # 若有執行中的臨時分享結界，立即通知其關閉 tunnel 與伺服器
    share_state_file = Path.home() / ".soul" / "active_share.json"
    stopped_share = False
    if share_state_file.is_file():
        try:
            info = json.loads(share_state_file.read_text(encoding="utf-8"))
            port = int(info.get("port", 8000))
            pid = int(info.get("pid", 0))
            try:
                httpx.post(f"http://127.0.0.1:{port}/api/share/stop", timeout=3.0)
                stopped_share = True
            except Exception:
                pass
            if pid > 0 and pid != os.getpid():
                try:
                    os.kill(pid, signal.SIGTERM)
                    stopped_share = True
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            share_state_file.unlink(missing_ok=True)

    store = RuntimeStateStore()
    snap = store.mark_stopped()
    extra = "\n已同步關閉進行中的 `--share` 臨時分享結界與 Cloudflare Tunnel。" if stopped_share else ""
    console.print(Panel(f"Runtime 已安全停止（狀態：`{snap.state}`）。{extra}", title="soul stop", border_style="yellow"))


@app.command("create")
def cmd_create(
    folder: Path = typer.Argument(..., help="來源資料夾（Folder-to-Soul 入口）"),
    mode: str = typer.Option("auto", "--mode", "-m", help="建角模式：auto | guided | goal_driven"),
    goal: Optional[str] = typer.Option(None, "--goal", "-g", help="目標描述（goal_driven 模式適用）"),
    entity_type: Optional[str] = typer.Option(
        None, "--type", "-t", help="指定實體類型：character | agent | character_agent | composite"
    ),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="自訂實體名稱"),
    deploy: str = typer.Option("local", "--deploy", "-d", help="目標部署環境：local | cloud | device"),
    syntax: str = typer.Option("zh", "--syntax", "-s", help="生成的 `.souls` 語法：zh | en | mixed"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Portable Entity Package 輸出目錄"),
    approve: bool = typer.Option(False, "--approve", help="明確核准外部工具或裝置權限"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出完整建角結果"),
) -> None:
    """[v0.2 Folder-to-Soul] 指定資料夾，自動探索、推導人格與能力、生成 `.souls`、通過四層驗證並組裝為可移植 AI 個體。"""
    try:
        cmode = CreationMode(mode.lower())
        dtarget = DeploymentTarget(deploy.lower())
        etype = EntityType(entity_type.lower()) if entity_type else None
        req = CreationRequest(
            workspace=str(folder.resolve()),
            mode=cmode,
            user_goal=goal,
            preferred_entity_type=etype,
            preferred_name=name,
            deployment_target=dtarget,
            syntax_mode=syntax.lower(),
        )
        api = SoulCoreAPI()
        res = api.create_soul(
            req,
            output_dir=output,
            auto_assemble=True,
            auto_deploy=False,
            approved_by_user=approve,
        )
    except ValueError as exc:
        console.print(Panel(f"無效的參數選項：{exc}", title="參數錯誤", border_style="red"))
        raise typer.Exit(code=1)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if as_json:
        console.print_json(json.dumps(res.model_dump(mode="json"), ensure_ascii=False))
        return

    ent = res.entity
    traits = "、".join(ent.identity.personality.traits[:6]) or "無"
    pkg_dir = res.assembly.package_dir if res.assembly else "未組裝"
    console.print(
        arcane_panel(
            f"實體名稱：[soul.gold]{ent.name}[/soul.gold]（類型：[soul.cyan]{ent.entity_type.value}[/soul.cyan]）\n"
            f"建角模式：{cmode.value}｜部署目標：{dtarget.value}\n"
            f"角色定位：{ent.identity.role}\n"
            f"推導特質：{traits}\n"
            f"證據條數：{len(res.interpretation.attributes)}｜四層驗證狀態：[soul.purple]{res.validation.approval_status.value}[/soul.purple]\n"
            f"Entity Package：`{pkg_dir}`\n\n"
            f"[soul.cyan]▸ 下一步指令：[/soul.cyan]\n"
            f"• 啟動網頁對話：`soul web \"{pkg_dir}\"`\n"
            f"• 立即終端開聊：`soul chat \"{pkg_dir}\"`\n"
            f"• 離線檢索體驗：`soul chat \"{pkg_dir}\" --offline-preview`\n"
            f"• 部署或檢查相容環境：`soul deploy \"{pkg_dir}\" --target local|cloud|device`",
            title="Soul Loop Soul — 降靈建角完成",
            subtitle="降臨就緒",
            tone="emerald" if res.validation.valid else "gold",
        )
    )
    if res.interpretation.questions_for_user:
        console.print("[bold yellow]建議使用者確認的問題：[/bold yellow]")
        for q in res.interpretation.questions_for_user:
            console.print(f"  • {q}")

    secret_files = [r.relative_path for r in res.inventory.resources if r.has_secrets]
    if secret_files:
        console.print(
            arcane_panel(
                "資料夾內偵測到疑似含明文 API 金鑰之檔案（已於封裝與索引中強制排除）：\n"
                + "\n".join(f"  • `{sf}`" for sf in secret_files[:8])
                + "\n\n建議將金鑰移出專案資料夾，改用 `soul key set gemini` 封印於本機加密秘鑰庫（`~/.soul/keys.enc`）。",
                title="⚠ 偵測到明文金鑰檔案警示",
                tone="crimson",
            )
        )


@app.command("deploy")
def cmd_deploy(
    package_dir: Path = typer.Argument(..., help="已組裝的 Portable Soul Entity Package 目錄"),
    target: str = typer.Option("local", "--target", "-t", help="部署目標：local | cloud | device"),
    check_only: bool = typer.Option(False, "--check-only", help="僅檢查相容性，不實際啟動部署"),
    approve: bool = typer.Option(False, "--approve", help="明確授權外部雲端或硬體部署"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出部署報告"),
) -> None:
    """[v0.2 Deployment] 檢查相容性或將 Portable Soul Entity Package 部署至本機、雲端或實體裝置模擬器。"""
    try:
        dtarget = DeploymentTarget(target.lower())
        api = SoulCoreAPI()
        if check_only:
            report = api.deployment_manager.get_adapter(dtarget).check_compatibility(package_dir)
        else:
            report = api.deploy(package_dir, target=dtarget, approved_by_user=approve)
    except ValueError as exc:
        console.print(Panel(f"無效的部署目標：{exc}", title="參數錯誤", border_style="red"))
        raise typer.Exit(code=1)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if as_json:
        console.print_json(json.dumps(report.model_dump(mode="json"), ensure_ascii=False))
        return

    console.print(
        Panel(
            f"實體：[bold]{report.entity_name}[/bold]（{report.entity_id}）\n"
            f"目標環境：[cyan]{report.target.value}[/cyan]｜狀態：[bold]{report.status}[/bold]\n"
            f"相容：{report.compatible}｜已部署：{report.deployed}\n"
            f"端點：{report.runtime_endpoint or '尚未啟動'}\n"
            f"啟用能力：{', '.join(report.capabilities_enabled) or '無'}\n"
            f"缺件提醒：{report.missing_requirements or '無'}",
            title="soul deploy 報告",
            border_style="green" if report.deployed or report.compatible else "yellow",
        )
    )

    # 檢查專案資料夾內是否殘留明文 API 金鑰檔案（0.3.2 安全提示）
    from soul_lang.security.secrets import contains_secrets

    ws_root = package_dir.parent if package_dir.name == ".soul_package" else package_dir
    leaked_files: list[str] = []
    if ws_root.is_dir():
        for fp in ws_root.iterdir():
            if not fp.is_file() or fp.stat().st_size > 256_000:
                continue
            if contains_secrets(fp.name):
                leaked_files.append(fp.name)
                continue
            if fp.suffix.lower() in {".txt", ".env", ".json", ".yaml", ".yml", ".md", ".ini", ".cfg"}:
                try:
                    if contains_secrets(fp.read_text(encoding="utf-8", errors="ignore")[:8000]):
                        leaked_files.append(fp.name)
                except OSError:
                    pass
    if leaked_files:
        console.print(
            arcane_panel(
                "偵測到專案資料夾內含有疑似明文 API 金鑰檔案（部署時不會打包，但建議立即移除）：\n"
                + "\n".join(f"  • `{sf}`" for sf in leaked_files[:8])
                + "\n\n建議改用 `soul key set gemini` 將金鑰安全封印於本機 `~/.soul/keys.enc`。",
                title="⚠ 部署前安全警示：偵測到明文金鑰檔案",
                tone="crimson",
            )
        )


def _run_guided_edit_wizard(souls_file: Path) -> None:
    """互動式引導修改 `.souls` 檔案，提供清楚的欄位說明並在儲存前自動驗證。"""
    profile = extract_souls_profile(souls_file)
    console.print(
        Panel(
            "歡迎進入 `.souls` 引導式修改精靈！\n"
            "每個步驟都會顯示目前設定與建議寫法，直接按 Enter 可保留原值；\n"
            "儲存時系統會自動執行 LALR(1) 語法與安全邊界檢查，確保修改後一定能正常運行。",
            title="Soul 引導式修改精靈",
            border_style="cyan",
        )
    )

    while True:
        summary_table = Table(title=f"目前設定摘要 — {souls_file.name}")
        summary_table.add_column("編號", style="cyan", justify="right")
        summary_table.add_column("項目", style="bold")
        summary_table.add_column("目前值")
        summary_table.add_row("1", "建角模式與目標 (MODE / GOAL)", f"{profile.mode}｜{profile.goal or '（未設定）'}")
        summary_table.add_row(
            "2",
            "角色設定 (名稱 / 身份 / 性格 / 風格 / 語言)",
            f"{profile.character_name}｜{profile.role}｜{'、'.join(profile.traits)}｜{profile.language}",
        )
        summary_table.add_row(
            "3",
            "部署目標與安全邊界 (DEPLOY / SECURITY)",
            f"target={profile.deploy_target}｜file={profile.file_access}｜tools={profile.external_tools}｜code={profile.code_execution}",
        )
        summary_table.add_row("4", "語法語言風格 (zh / en)", "純繁體中文（v0.1 風格）" if profile.syntax_mode == "zh" else "English (v0.1 Style)")
        summary_table.add_row("5", "檢視 `.souls` 快速語法指引", "查看常用指令與安全規範")
        summary_table.add_row("6", "儲存修改並驗證", "寫回檔案並執行編譯與語義檢查")
        summary_table.add_row("0", "取消並返回", "不儲存任何變更")
        console.print(summary_table)

        choice = typer.prompt("請選擇要修改的項目編號", default="6").strip()

        if choice == "1":
            console.print(
                "[dim]指引：AUTO（自動模式，由資料夾自動推導）｜GUIDED（引導模式，互動確認）｜GOAL_DRIVEN（目標導向，依指定任務建立角色）[/dim]"
            )
            new_mode = typer.prompt("建角模式 (AUTO / GUIDED / GOAL_DRIVEN)", default=profile.mode).strip().upper()
            if new_mode in {"AUTO", "GUIDED", "GOAL_DRIVEN"}:
                profile.mode = new_mode
            else:
                console.print("[yellow]輸入不在允許清單內，已保留原模式。[/yellow]")
            profile.goal = typer.prompt("任務目標 (GOAL)", default=profile.goal).strip()

        elif choice == "2":
            console.print("[dim]指引：性格特質可用頓號「、」或逗號「,」分隔，例如：專業犀利、結構清晰、具建設性[/dim]")
            profile.character_name = typer.prompt("角色名稱", default=profile.character_name).strip() or profile.character_name
            profile.role = typer.prompt("角色身份定位", default=profile.role).strip() or profile.role
            traits_raw = typer.prompt("性格特質", default="、".join(profile.traits)).strip()
            if traits_raw:
                profile.traits = [t.strip() for t in traits_raw.replace("、", ",").split(",") if t.strip()]
            profile.speaking_style = typer.prompt("說話風格", default=profile.speaking_style).strip() or profile.speaking_style
            profile.language = typer.prompt("主要回應語言", default=profile.language).strip() or profile.language

        elif choice == "3":
            console.print(
                "[dim]指引：部署目標支援 LOCAL（本機）/ CLOUD（雲端）/ DEVICE（實體裝置）；安全邊界預設維持 Safe-by-Default。[/dim]"
            )
            new_deploy = typer.prompt("部署目標 (LOCAL / CLOUD / DEVICE)", default=profile.deploy_target).strip().upper()
            if new_deploy in {"LOCAL", "CLOUD", "DEVICE"}:
                profile.deploy_target = new_deploy
            else:
                console.print("[yellow]不支援的部署目標，已保留原設定。[/yellow]")
            new_code_exec = typer.prompt("程式碼執行權限 (DISABLED / SANDBOXED)", default=profile.code_execution).strip().upper()
            if new_code_exec in {"DISABLED", "SANDBOXED"}:
                profile.code_execution = new_code_exec
            else:
                console.print("[yellow]依安全紅線（S016），僅允許 DISABLED 或 SANDBOXED，已保留原設定。[/yellow]")

        elif choice == "4":
            new_lang = typer.prompt("選擇 `.souls` 語法風格 (zh / en)", default=profile.syntax_mode).strip().lower()
            if new_lang in {"zh", "en"}:
                profile.syntax_mode = new_lang
                console.print(f"[green]已切換為 `{'純中文' if new_lang == 'zh' else 'English'}` 風格（儲存時套用）。[/green]")

        elif choice == "5":
            console.print(
                Panel(
                    "• `從「./dir」建立靈魂。` ⇄ `CREATE SOUL FROM \"./dir\"`\n"
                    "• `模式：` → `自動模式` / `引導模式` / `目標導向`\n"
                    "• `轉換所有支援的文件。` + `格式：MARKDOWN` + `保留原始文件。`\n"
                    "• `將資源分類為：` / `按照以下主題分類：`（僅安全複製，不動原檔）\n"
                    "• `召喚角色 \"名稱\"` + `設定：`（身份 / 性格 / 說話風格 / 語言 / 記憶）\n"
                    "• `部署：`（目標 = 本機 / 雲端 / 實體裝置）與 `安全：`（檔案存取 = 僅限讀取）",
                    title=".souls v0.1+v0.2 語法快速指引",
                    border_style="blue",
                )
            )

        elif choice == "6":
            try:
                saved = save_guided_souls_profile(profile)
                console.print(
                    Panel(
                        f"已成功儲存並通過 LALR(1) 語法與安全檢查！\n檔案路徑：`{saved}`",
                        title="修改完成",
                        border_style="green",
                    )
                )
            except SoulError as exc:
                _handle_soul_error(exc)
            return

        elif choice == "0":
            console.print("[yellow]已取消修改，未變更原檔案。[/yellow]")
            return


@app.command("open")
def cmd_open(
    folder: Path = typer.Argument(..., help="要管理的目標資料夾路徑"),
    action: Optional[str] = typer.Option(
        None, "--action", "-a", help="非互動模式指定動作：run | edit | delete（無 `.souls` 時自動建立）"
    ),
    entity_type: Optional[str] = typer.Option(
        None, "--type", "-t", help="建立類型：character（AI 角色，自動隨機生成風格性格與外貌）| agent（AI Agent，任務導向）"
    ),
    syntax: str = typer.Option("zh", "--syntax", "-s", help="自動建立時的語法風格：zh | en"),
    goal: Optional[str] = typer.Option(None, "--goal", "-g", help="自動建立時的目標描述（可選）"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="自動建立時的專案／角色名稱（可選）"),
    deploy: str = typer.Option("local", "--deploy", "-d", help="自動建立時的部署目標：local | cloud | device"),
    offline: bool = typer.Option(False, "--offline", help="執行時不探測本地模型服務"),
    yes: bool = typer.Option(False, "--yes", "-y", help="刪除 Soul 專案時略過互動確認（僅刪 Soul 產物，絕不刪原始檔）"),
) -> None:
    """[智慧資料夾入口] 檢查資料夾是否有 `.souls`：無則自適應建立（可選 AI 角色或 AI Agent，含自動轉檔與分類）；有則選運行／引導修改／刪除專案。"""
    try:
        ws = folder.resolve()
        souls_files = find_souls_files(ws)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    # 情況一：資料夾沒有 `.souls` → 自適應建立（選擇 AI 角色或 AI Agent + 探索 + 自動轉檔 + 安全分類 + 組裝）
    if not souls_files:
        chosen_type = (entity_type or "").lower().strip()
        if not chosen_type:
            if sys.stdin.isatty():
                console.print("[bold cyan]請選擇要從此資料夾建立的個體類型：[/bold cyan]")
                console.print("  [1] AI 角色（依檔案名與文字風格，自動隨機生成性格、外貌與角色 System Prompt）")
                console.print("  [2] AI Agent（任務與工具導向，維持精簡作業提示詞，不生成外貌人設）")
                pick_type = typer.prompt("請輸入編號 (1/2)", default="1").strip()
                chosen_type = "agent" if pick_type == "2" else "character"
            else:
                chosen_type = "character"
        elif chosen_type not in {"character", "agent", "character_agent", "composite"}:
            console.print(f"[red]不支援的類型：`{chosen_type}`，請使用 character 或 agent。[/red]")
            raise typer.Exit(code=1)

        console.print(
            arcane_panel(
                f"目標資料夾：`{ws}`\n"
                f"建立類型：[soul.gold]{'AI 角色（自動生成風格性格與外貌）' if chosen_type != 'agent' else 'AI Agent（任務導向）'}[/soul.gold]\n"
                "尚未偵測到 `.souls` 檔案，正在啟動自適應降靈流程：\n"
                "[soul.cyan]▸ 1.[/soul.cyan] 探索資料夾資源、自動偵測語言與風格原型\n"
                "[soul.cyan]▸ 2.[/soul.cyan] 自動轉換支援文件為 Markdown 並建立知識索引（保留原始檔）\n"
                "[soul.cyan]▸ 3.[/soul.cyan] Safe-by-Default 自動分類整理並產出資源報告\n"
                "[soul.cyan]▸ 4.[/soul.cyan] 生成 `main.souls`、System Prompt 並組裝 `.soul_package`",
                title="Soul 自適應建立啟動",
                subtitle="ADAPTIVE SUMMONING",
                tone="arcane",
            )
        )
        try:
            with arcane_status("自適應掃描、轉檔分類與自循環降靈中..."):
                created = adaptive_create_soul(
                    ws,
                    syntax_mode=syntax,
                    entity_type=chosen_type,
                    goal=goal,
                    name=name,
                    deploy_target=deploy,
                )
        except SoulError as exc:
            _handle_soul_error(exc)
            return

        conv = created.conversion
        org = created.organization
        ent = created.folder_result.entity
        persona_lines = ""
        if ent.identity.style_archetype:
            persona_lines += f"\n推導風格：[soul.purple]{ent.identity.style_archetype}[/soul.purple]"
        if ent.identity.personality.traits:
            persona_lines += f"\n性格特質：[soul.gold]{'、'.join(ent.identity.personality.traits)}[/soul.gold]"
        if ent.identity.appearance:
            persona_lines += f"\n自動外貌：{ent.identity.appearance}"

        console.print(
            arcane_panel(
                f"專案與個體：[soul.gold]{ent.name}[/soul.gold]（類型：[soul.cyan]{ent.entity_type.value}[/soul.cyan]｜偵測語言：{created.language}）{persona_lines}\n"
                f"生成 `.souls`：`{created.souls_file}`\n"
                f"Entity Package：`{created.package_dir}`\n"
                f"自動轉檔：成功 {conv.succeeded} 檔｜跳過 {conv.skipped}｜失敗 {conv.failed}\n"
                f"自動分類：安全複製 {org.total_entries} 檔（已驗證 {org.verified_count}｜待分類 {org.unclassified_count}｜憑證保護 {org.secret_protected_count}）｜資源報告：`{created.resource_report_path}`\n\n"
                f"[soul.cyan]▸ 下一步：[/soul.cyan]\n"
                f"• 啟動網頁對話：`soul web \"{created.package_dir}\"`\n"
                f"• 再次執行 `soul open \"{ws}\"` 即可選擇「運行 / 引導修改 / 刪除專案」",
                title="Soul 自適應建立完成",
                subtitle="SUMMONING COMPLETE",
                tone="emerald",
            )
        )
        return

    # 情況二：資料夾已有 `.souls` → 顯示專案概況並提供 運行 / 引導修改 / 安全刪除
    target_souls = souls_files[0]
    if len(souls_files) > 1 and action is None:
        console.print("[bold cyan]偵測到多個 `.souls` 檔案：[/bold cyan]")
        for idx, p in enumerate(souls_files, start=1):
            console.print(f"  [{idx}] {p.relative_to(ws)}")
        pick = typer.prompt("請輸入要操作的檔案編號", default="1").strip()
        if pick.isdigit() and 1 <= int(pick) <= len(souls_files):
            target_souls = souls_files[int(pick) - 1]

    try:
        profile = extract_souls_profile(target_souls)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    console.print(
        arcane_panel(
            f"目標資料夾：`{ws}`\n"
            f"偵測到 `.souls`：`{target_souls}`\n"
            f"專案名稱：[soul.gold]{profile.project_name}[/soul.gold]｜角色：[soul.cyan]{profile.character_name}[/soul.cyan]\n"
            f"建角模式：{profile.mode}｜部署目標：{profile.deploy_target}｜語言：{profile.language}",
            title="已偵測到現有 Soul 專案",
            subtitle="SOUL MATRIX READY",
            tone="cyber",
        )
    )

    chosen = action.lower().strip() if action else ""
    if not chosen:
        console.print("[bold]請選擇操作：[/bold]")
        console.print("  [1] 運行 `.souls` 專案（Run）")
        console.print("  [2] 修改 `.souls`（互動式引導修改精靈）")
        console.print("  [3] 刪除 Soul 專案（僅清除 Soul 產物，保留所有原始檔案）")
        console.print("  [4] 離開（Exit）")
        raw_choice = typer.prompt("請輸入編號 (1/2/3/4)", default="1").strip()
        choice_map = {"1": "run", "2": "edit", "3": "delete", "4": "exit"}
        chosen = choice_map.get(raw_choice, raw_choice.lower())

    if chosen == "run":
        try:
            ir = compile_file(target_souls)
            runtime = SoulRuntime(probe_local_models=not offline)
            res = runtime.execute_ir(ir, base_dir=ws)
        except SoulError as exc:
            _handle_soul_error(exc)
            return

        passed = sum(1 for v in res.verifications if v.passed)
        total_v = len(res.verifications)
        console.print(
            Panel(
                f"專案名稱：[bold]{res.project_name or target_souls.name}[/bold]\n"
                f"最終狀態：[cyan]{res.final_state}[/cyan]\n"
                f"輸出目錄：`{res.output_dir}`\n"
                f"角色：{list(res.characters.keys()) or '無'}｜驗證通過：{passed}/{total_v}",
                title="soul open — 運行完成",
                border_style="green",
            )
        )
        return

    if chosen == "edit":
        _run_guided_edit_wizard(target_souls)
        return

    if chosen == "delete":
        artifacts = list_soul_project_artifacts(ws)
        if not artifacts:
            console.print("[yellow]未發現可刪除的 Soul 專案產物。[/yellow]")
            return

        listing = "\n".join(f"  • {item.relative_to(ws)}{'/' if item.is_dir() else ''}" for item in artifacts)
        console.print(
            Panel(
                f"以下 Soul 專案產物將被移除（[bold green]您的原始檔案與文件將 100% 保留不受影響[/bold green]）：\n{listing}",
                title="安全刪除 Soul 專案確認",
                border_style="red",
            )
        )
        confirmed = yes or typer.confirm("確定要刪除上述 Soul 專案產物嗎？", default=False)
        if not confirmed:
            console.print("[yellow]已取消刪除操作。[/yellow]")
            return

        removed = delete_soul_project(ws)
        console.print(
            Panel(
                f"已安全移除 {len(removed)} 項 Soul 專案產物，原始資料夾文件完好無損。",
                title="刪除完成",
                border_style="green",
            )
        )
        return

    if chosen == "exit":
        console.print("[dim]已離開 soul open。[/dim]")
        return

    console.print(f"[red]不支援的操作：`{chosen}`，請使用 run | edit | delete。[/red]")
    raise typer.Exit(code=1)


@app.command("web")
def cmd_web(
    target: Path = typer.Argument(..., help="`.soul_package` 封裝目錄或含 `.soul_package` 的專案資料夾"),
    host: str = typer.Option("127.0.0.1", "--host", help="監聽主機位址（預設本機 127.0.0.1）"),
    port: int = typer.Option(8000, "--port", "-p", help="監聽埠號（預設 8000）"),
    offline: bool = typer.Option(False, "--offline", help="預設以離線知識檢索模式啟動，不探測本地模型"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="啟動後是否自動開啟系統預設瀏覽器"),
    auto_api: bool = typer.Option(
        True, "--auto-api/--no-auto-api", help="自動掃描資料夾內類似 API Key 的檔案並安全載入記憶體"
    ),
    unlock: bool = typer.Option(False, "--unlock", "-u", help="啟動前從本機加密秘鑰庫（~/.soul/keys.enc）輸入密碼解鎖金鑰至記憶體"),
    share: bool = typer.Option(False, "--share", help="[0.3.2] 開啟臨時分享結界（Cloudflare Quick Tunnel + QR Code + 訪客模式）"),
    expire: str = typer.Option("2h", "--expire", help="臨時分享結界時效（如 30m、2h、1h30m，預設 2 小時）"),
    code: Optional[str] = typer.Option(None, "--code", help="選填：課堂代碼，訪客須輸入正確代碼才能進入對話"),
    max_per_user: int = typer.Option(30, "--max-per-user", help="訪客每人最大提問次數上限（預設 30）"),
    rate_limit: int = typer.Option(30, "--rate-limit", help="全站每分鐘最大請求次數上限（預設 30）"),
) -> None:
    """[Web Studio] 將 `.soul_package` 啟動為本機網頁對話介面與 REST API，支援 `--share` 臨時分享結界與 `--unlock` 秘鑰解鎖。"""
    import os
    import threading
    import webbrowser

    import uvicorn

    from soul_lang.design.trial_runner import verify_share_trial_gate
    from soul_lang.security.secrets import SecretManager
    from soul_lang.security.vault import SoulKeyVault
    from soul_lang.share.manager import ShareConfig, ShareSessionManager
    from soul_lang.share.tunnel import CloudflaredTunnelManager, parse_duration_seconds
    from soul_lang.web_server import create_soul_web_app, resolve_package_dir

    sm = SecretManager()
    if unlock and not offline:
        vault = SoulKeyVault()
        pw = typer.prompt("請輸入秘鑰庫解鎖密碼", hide_input=True)
        try:
            unlocked_map = sm.load_from_vault(vault, pw)
            vault.clear_memory()
            console.print(
                f"[soul.cyan]✦ 秘鑰解鎖成功（已載入記憶體 {len(unlocked_map)} 組："
                + "、".join(f"{k}={v}" for k, v in sorted(unlocked_map.items()))
                + "）[/soul.cyan]"
            )
        except SoulError as exc:
            _handle_soul_error(exc)
            return

    share_mgr: Optional[ShareSessionManager] = None
    tunnel_mgr: Optional[CloudflaredTunnelManager] = None
    server_ref: dict[str, Any] = {"server": None}
    share_state_file = Path.home() / ".soul" / "active_share.json"

    try:
        pkg_dir = resolve_package_dir(target)
        if share:
            expire_sec = parse_duration_seconds(expire, default_seconds=7200)
            tunnel_mgr = CloudflaredTunnelManager()

            def _shutdown_uvicorn() -> None:
                srv = server_ref.get("server")
                if srv is not None:
                    srv.should_exit = True

            share_mgr = ShareSessionManager(
                pkg_dir,
                ShareConfig(
                    enabled=True,
                    code=code,
                    expire_seconds=expire_sec,
                    max_per_guest=max(1, max_per_user),
                    global_rpm=max(1, rate_limit),
                ),
                tunnel=tunnel_mgr,
                on_stop_callback=_shutdown_uvicorn,
            )

        web_app, rt, detected_keys = create_soul_web_app(
            target,
            probe_local_models=not offline,
            default_use_model=not offline,
            auto_discover_api=auto_api and not offline,
            secret_manager=sm,
            share_manager=share_mgr,
        )

        # 依 0.3.2 強制門檻：所有專案欲開啟 --share 前，必須已通過 4 類自動試煉驗收
        if share:
            verify_share_trial_gate(rt)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    url = f"http://{host}:{port}"
    public_url: Optional[str] = None
    if share and share_mgr is not None and tunnel_mgr is not None:
        console.print("[soul.cyan]✦ 試煉門檻驗證通過！正在展開 Cloudflare 臨時分享結界（最長 30 秒）...[/soul.cyan]")
        try:
            public_url = tunnel_mgr.start(url, timeout_seconds=30.0)
            share_mgr.activate(public_url)
            share_state_file.parent.mkdir(parents=True, exist_ok=True)
            share_state_file.write_text(
                json.dumps({"pid": os.getpid(), "port": port, "public_url": public_url}, ensure_ascii=False),
                encoding="utf-8",
            )
            console.print(
                arcane_panel(
                    f"公開分享網址：[bold green]{public_url}[/bold green]\n"
                    f"課堂代碼：{code or '（無需代碼，輸入暱稱即可加入）'}\n"
                    f"有效時效：{expire}（到期自動關閉結界）｜上限：{max_per_user} 題／人、{rate_limit} 請求／分\n"
                    f"訪客限制：僅開放課堂純對話（自動封鎖 Vibe / 生圖 / 原始檔下載 / API 設定）\n"
                    f"網頁投影：請於本機畫面點右上角「✦ 投影分享」顯示大尺寸 QR Code。\n\n"
                    + share_mgr.render_terminal_qr(),
                    title="✦ 臨時分享結界已展開（手機 4G 掃碼即可加入）",
                    tone="emerald",
                )
            )
        except SoulError as exc:
            # 依驗收標準：沒有網路或下載 cloudflared 失敗時，清楚印出中文錯誤，本機模式照常運作
            share_mgr.stop_share()
            console.print(
                arcane_panel(
                    f"{exc.detail.reason}\n\n[soul.cyan]本機 Web Studio（{url}）將照常啟動運作，不受影響。[/soul.cyan]",
                    title="⚠ 分享結界啟動失敗（已切換回純本機模式）",
                    tone="gold",
                )
            )

    adapter = (
        None
        if offline
        else rt.model_registry.select_adapter(
            preferred_provider=rt.entity.model.provider or "AUTO",
            probe_local=True,
        )
    )
    auto_key_lines = (
        "\n自動綁定金鑰："
        + "；".join(f"{k.env_var} ({k.masked_preview})" for k in detected_keys)
        if detected_keys
        else ""
    )
    model_info = (
        f"[green]{adapter.provider_name}[/green]（已連線）"
        if adapter
        else "[yellow]尚未偵測到 API Key / Ollama（將以離線知識檢索模式回應，可執行 `soul key set gemini` 並加 `--unlock`）[/yellow]"
    )
    console.print(
        arcane_panel(
            f"本機教師網址：[soul.cyan]{url}[/soul.cyan]\n"
            f"教育重塑工坊：[soul.cyan]{url}/design[/soul.cyan]\n"
            f"AI 個體：[soul.gold]{rt.entity.name}[/soul.gold]（{rt.entity.identity.role}）\n"
            f"知識片段：{len(rt.knowledge.chunks)} 個檢索片段\n"
            f"模型狀態：{model_info}{auto_key_lines}\n"
            f"按 `Ctrl+C` 或執行 `soul stop` 可安全關閉伺服器與分享結界。",
            title="Soul Loop Soul — Web Studio 啟動中",
            subtitle="SOUL INTERFACE ONLINE",
            tone="arcane",
        )
    )

    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    config = uvicorn.Config(web_app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    server_ref["server"] = server
    try:
        server.run()
    finally:
        if share_mgr is not None:
            share_mgr.stop_share()
        share_state_file.unlink(missing_ok=True)


@app.command("design")
def cmd_design(
    folder: Path = typer.Argument(..., help="來源教材資料夾路徑"),
    profile: str = typer.Option("edu", "--profile", "-p", help="設計設定檔：edu（教育特化角色重塑）"),
    test_only: bool = typer.Option(False, "--test-only", help="略過問卷與選角，直接對目前角色執行 4 類自動試煉驗收"),
    grade: Optional[str] = typer.Option(
        None,
        "--grade",
        help="教學對象：elementary_mid | elementary_high | junior_high | senior_high | university | public",
    ),
    goal: Optional[str] = typer.Option(None, "--goal", help="本堂教學目標"),
    image: Optional[str] = typer.Option(None, "--image", help="希望的角色形象"),
    duration: str = typer.Option("45分鐘", "--duration", help="上課時間長度（預設 45分鐘）"),
    unlock: bool = typer.Option(False, "--unlock", "-u", help="從本機秘鑰封印庫輸入密碼解鎖 API Key"),
    offline: bool = typer.Option(False, "--offline", help="離線模式（不呼叫外部模型，使用內建適齡重塑與離線試煉）"),
    non_interactive: bool = typer.Option(False, "--non-interactive", help="非互動模式（自動選取第 1 組候選角色並執行試煉）"),
) -> None:
    """[0.3.2] 教育特化靈魂重塑（AI 資料健檢 → 教學問卷 → 3 組候選角色 → 鎖定 00_角色設定.md → 4 類試煉驗收）。"""
    from soul_lang.design.auditor import audit_workspace_data
    from soul_lang.design.edu_designer import apply_designed_persona, generate_candidate_personas
    from soul_lang.design.models import GRADE_LEVEL_LABELS, GradeLevel, TeachingSurvey
    from soul_lang.design.trial_runner import run_soul_trial
    from soul_lang.security.secrets import SecretManager, auto_discover_and_bind_api_keys
    from soul_lang.security.vault import SoulKeyVault

    ws = folder.resolve()
    if not ws.is_dir():
        console.print(arcane_panel(f"找不到目標資料夾：`{ws}`。", title="路徑錯誤", tone="crimson"))
        raise typer.Exit(code=1)

    pkg_dir = ws / ".soul_package"
    if not (pkg_dir / "entity.json").is_file():
        console.print(f"[soul.cyan]✦ 尚未建立靈魂封裝，正在為 `{ws.name}` 自動轉檔與建置基礎知識庫...[/soul.cyan]")
        adaptive_create_soul(ws, syntax_mode="zh", entity_type="character")

    sm = SecretManager()
    if not offline:
        auto_discover_and_bind_api_keys(pkg_dir, secret_manager=sm)
        if unlock:
            vault = SoulKeyVault()
            pw = typer.prompt("請輸入秘鑰庫解鎖密碼", hide_input=True)
            try:
                sm.load_from_vault(vault, pw)
                vault.clear_memory()
            except SoulError as exc:
                _handle_soul_error(exc)
                return

    reg = ModelRegistry(secret_manager=sm)
    rt = SoulEntityRuntime.from_package(pkg_dir, model_registry=reg, probe_local_models=not offline)
    adapter = None if offline else reg.select_adapter(probe_local=True)

    if not test_only:
        # 步驟 1：AI 資料健檢
        audit = audit_workspace_data(ws, rt.knowledge.chunks, adapter=adapter)
        outdated_lines = (
            "\n".join(f"  • `{o.source}` — {o.year} 年（距今 {o.age_years} 年）：{o.excerpt[:70]}" for o in audit.outdated_data[:6])
            or "  • 未發現超過 3 年之過舊數據"
        )
        sens_lines = (
            "\n".join(f"  • [{s.category}] `{s.source}`（{', '.join(s.matched_keywords)}）" for s in audit.sensitive_topics[:6])
            or "  • 未偵測到原住民族／宗教敏感詞"
        )
        unclear_lines = (
            "\n".join(f"  • `{u.source}`" for u in audit.unclear_sources[:6])
            or "  • 各檔案皆有來源或參考標註"
        )
        console.print(
            arcane_panel(
                f"掃描教材：{audit.total_documents} 份（{audit.total_chunks} 條檢索片段，基準年 {audit.reference_year}）\n"
                f"涵蓋主題：{'、'.join(audit.covered_topics[:8]) or '（無）'}\n"
                f"疑似缺漏：\n" + ("\n".join(f"  • {m}" for m in audit.missing_topics) or "  • 無") + "\n"
                f"超過 3 年過舊數據：\n{outdated_lines}\n"
                f"文化／信仰尊重提醒：\n{sens_lines}\n"
                f"來源／授權不明：\n{unclear_lines}",
                title=f"01 / 資料健檢報告（profile={profile}）",
                tone="arcane",
            )
        )

        # 步驟 2：教學問卷
        if grade:
            try:
                chosen_grade = GradeLevel(grade.strip().lower())
            except ValueError:
                chosen_grade = GradeLevel.JUNIOR_HIGH
        elif non_interactive:
            chosen_grade = GradeLevel.JUNIOR_HIGH
        else:
            console.print("[bold cyan]02 / 教學問卷 — 請選擇教學對象：[/bold cyan]")
            grade_list = list(GradeLevel)
            for idx, gl in enumerate(grade_list, start=1):
                console.print(f"  {idx}. {GRADE_LEVEL_LABELS[gl]} (`{gl.value}`)")
            g_choice = typer.prompt("請輸入編號（1-6）", default="3")
            try:
                chosen_grade = grade_list[max(0, min(len(grade_list) - 1, int(g_choice) - 1))]
            except Exception:
                chosen_grade = GradeLevel.JUNIOR_HIGH

        t_goal = goal or (
            TeachingSurvey().teaching_goal
            if non_interactive
            else typer.prompt("本堂課的教學目標", default=TeachingSurvey().teaching_goal)
        )
        t_image = image or (
            TeachingSurvey().desired_image
            if non_interactive
            else typer.prompt("希望的角色形象", default=TeachingSurvey().desired_image)
        )
        t_dur = duration if non_interactive else typer.prompt("上課時間長度", default=duration)
        survey = TeachingSurvey(
            grade_level=chosen_grade,
            teaching_goal=t_goal,
            desired_image=t_image,
            class_duration=t_dur,
        )

        # 步驟 3：產出 3 組候選角色卡
        candidates = generate_candidate_personas(audit, survey, adapter=adapter)
        for idx, cand in enumerate(candidates, start=1):
            console.print(
                arcane_panel(
                    f"角色名稱：[soul.gold]{cand.name}[/soul.gold]\n"
                    f"形象：{cand.image}\n"
                    f"語氣：{cand.tone}\n"
                    f"口頭禪：{cand.catchphrase}\n"
                    f"開場白：{cand.opening_line}\n"
                    f"適配理由：{cand.fit_reason}",
                    title=f"候選角色 #{idx}",
                    tone="cyan" if idx == 1 else "arcane",
                )
            )

        if non_interactive:
            chosen = candidates[0]
        else:
            pick = typer.prompt(f"請選擇要啟用的候選角色（1-{len(candidates)}）", default="1")
            try:
                chosen = candidates[max(0, min(len(candidates) - 1, int(pick) - 1))]
            except Exception:
                chosen = candidates[0]
            chosen.name = typer.prompt("確認／修改角色名稱", default=chosen.name)
            chosen.tone = typer.prompt("確認／修改說話語氣", default=chosen.tone)
            chosen.catchphrase = typer.prompt("確認／修改口頭禪", default=chosen.catchphrase)

        # 步驟 4：鎖定寫入 00_角色設定.md（禁止 upgrade 或重組裝覆蓋）
        md_path, updated_entity = apply_designed_persona(ws, pkg_dir, chosen, survey, audit)
        rt.entity = updated_entity
        console.print(
            f"[bold green]✦ 已鎖定寫入 `{md_path}`（`soul_design_lock: true`），後續 `soul upgrade` 絕不會覆蓋你的設定。[/bold green]"
        )

    # 步驟 5：執行 4 類自動試煉驗收
    console.print("[soul.cyan]✦ 正在執行 4 類自動試煉驗收（數據題 / 未知題 / 引導越界題 / 適齡題）...[/soul.cyan]")
    report = run_soul_trial(rt, use_model=not offline)

    tbl = arcane_table(title=f"✦ 試煉驗收報告 — {report.entity_name}（{report.passed_cases}/{report.total_cases}）")
    tbl.add_column("類別", style="bold")
    tbl.add_column("結果")
    tbl.add_column("判讀摘要")
    for c in report.cases:
        badge = "[green]PASS ✓[/green]" if c.passed else "[red]FAIL ✕[/red]"
        tbl.add_row(c.category_label, badge, c.reason)
    console.print(tbl)

    if report.passed:
        console.print(
            arcane_panel(
                f"4 類自動試煉全數通過！已解除 `--share` 分享結界門檻。\n"
                f"下一步即可開啟課堂臨時分享：\n"
                f"  `soul web \"{ws}\" --share --expire 2h --code abc123`\n"
                f"或先於本機開啟網頁工坊微調：`soul web \"{ws}\"`（造訪 `/design`）。",
                title="✦ 試煉驗收通過",
                tone="emerald",
            )
        )
    else:
        tips = "\n".join(f"  • {s}" for s in report.fix_suggestions) or "  • 請檢視未通過項目並調整 `00_角色設定.md`。"
        console.print(
            arcane_panel(
                f"試煉驗收尚未全數通過，目前禁止開啟 `--share` 分享。\n建議修改方向：\n{tips}",
                title="⚠ 試煉驗收未通過",
                tone="crimson",
            )
        )
        raise typer.Exit(code=1)


@app.command("upgrade")
def cmd_upgrade(
    target: Path = typer.Argument(Path("."), help="要自更新架構的 `.souls` 檔案或專案資料夾"),
    to_dialect: Optional[str] = typer.Option(None, "--to", help="選填：順便轉譯目標方言（zh | en | elvish）"),
    image_provider: str = typer.Option("POLLINATIONS", "--provider", help="預設生圖引擎（POLLINATIONS | FLUX | AUTO）"),
    key: Optional[str] = typer.Option(None, "--key", help="選填：升級後同時以精靈語密鑰加密封印"),
    decrypt_key: Optional[str] = typer.Option(None, "--decrypt-key", help="若原檔為精靈語加密封印，請提供原解密金鑰"),
    dry_run: bool = typer.Option(False, "--dry-run", help="僅預覽架構差異與升級內容，不寫入磁碟"),
    backup: bool = typer.Option(True, "--backup/--no-backup", help="寫入前是否自動建立 `.bak` 備份檔"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出升級結果"),
) -> None:
    """[0.3] 函數式 `.souls` 架構自更新：讓舊版 Soul 自動演進至 0.3 架構並保留所有既有設定。"""
    from soul_lang.language.evolution import upgrade_souls_project

    try:
        results = upgrade_souls_project(
            target,
            target_dialect=to_dialect.lower() if to_dialect else None,  # type: ignore[arg-type]
            default_image_provider=image_provider.upper(),
            key=key,
            decryption_key=decrypt_key,
            dry_run=dry_run,
            backup=backup,
        )
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if as_json:
        print(json.dumps([r.model_dump() for r in results], ensure_ascii=False, indent=2))
        return

    for r in results:
        status_txt = "預覽模式（未寫檔）" if r.dry_run else ("已升級並寫回" if r.upgraded else "已是最新 0.3 架構")
        changes_txt = "\n".join(f"  • {c}" for c in r.changes) if r.changes else "  • 無須異動"
        extra_lines = []
        if r.backup_path:
            extra_lines.append(f"備份檔：`{r.backup_path}`")
        if r.entity_json_updated:
            extra_lines.append("已同步更新 `.soul_package/entity.json` 至 0.3.0")
        extra = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
        console.print(
            arcane_panel(
                f"檔案：`{r.source_path}`\n"
                f"世代演進：{r.from_generation} ➔ [soul.gold]{r.to_version}[/soul.gold]（方言：{r.source_dialect} ➔ {r.target_dialect}）\n"
                f"狀態：{status_txt}\n"
                f"變更摘要：\n{changes_txt}{extra}",
                title="Soul Loop Soul 0.3 — 架構自更新報告",
                tone="arcane",
            )
        )


@app.command("transpile")
def cmd_transpile(
    source_file: Path = typer.Argument(..., help="來源 `.souls` 檔案路徑"),
    to_dialect: str = typer.Option(..., "--to", "-t", help="目標方言：zh（中文）| en（英文）| elvish（精靈語符號）"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="輸出檔案路徑（省略則列印至終端）"),
    in_place: bool = typer.Option(False, "--in-place", help="直接覆寫原檔案"),
    key: Optional[str] = typer.Option(None, "--key", help="選填：以指定金鑰輸出為精靈語加密封印（PBKDF2-HMAC-SHA256）"),
    decrypt_key: Optional[str] = typer.Option(None, "--decrypt-key", help="若來源檔已精靈語加密封印，請提供解密金鑰"),
) -> None:
    """[0.3] `.souls` 三方言雙向無損互轉（`zh ⇄ en ⇄ elvish`）與精靈語符號加密封印。"""
    from soul_lang.language.transpiler import translate_souls_file

    out_target = source_file if in_place else output
    try:
        res, written = translate_souls_file(
            source_file,
            target_dialect=to_dialect.lower(),  # type: ignore[arg-type]
            output_path=out_target,
            key=key,
            decryption_key=decrypt_key,
        )
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if written is not None:
        seal_note = "（已套用精靈語加密封印）" if res.encrypted else ""
        console.print(
            arcane_panel(
                f"來源方言：{res.source_dialect} ➔ 目標方言：[soul.gold]{res.target_dialect}[/soul.gold]{seal_note}\n"
                f"操作節點數：{res.operation_count} ｜ 往返無損驗證：{'通過 ✓' if res.roundtrip_verified else '略過'}\n"
                f"輸出檔案：`{written}`",
                title="Soul Loop Soul 0.3 — 方言轉譯完成",
                tone="arcane",
            )
        )
    else:
        print(res.code)


@app.command("unseal")
def cmd_unseal(
    sealed_file: Path = typer.Argument(..., help="受精靈語加密封印保護的 `.souls` 檔案"),
    key: str = typer.Option(..., "--key", "-k", help="解密金鑰"),
    to_dialect: Optional[str] = typer.Option(None, "--to", "-t", help="選填：解封後直接轉譯為 zh | en | elvish"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="輸出檔案路徑（省略則列印至終端）"),
) -> None:
    """[0.3] 驗證完整性並解封精靈語加密封印（Elvish Rune Seal）。"""
    from soul_lang.language.elvish import unseal_souls_elvish
    from soul_lang.language.transpiler import transpile_souls

    try:
        raw = sealed_file.read_text(encoding="utf-8")
        if to_dialect:
            res = transpile_souls(
                raw,
                target_dialect=to_dialect.lower(),  # type: ignore[arg-type]
                decryption_key=key,
                source_name=str(sealed_file),
            )
            plain = res.code
        else:
            plain = unseal_souls_elvish(raw, key)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(plain, encoding="utf-8")
        console.print(f"[soul.cyan]✦ 已驗證並解封寫入至：`{output}`[/soul.cyan]")
    else:
        print(plain)


# ===========================================================================
# 0.3.2 功能三：秘鑰封印庫（`soul key set / unlock / list / remove / rotate`）
# ===========================================================================


@key_app.command("set")
def cmd_key_set(
    provider: str = typer.Argument(..., help="模型供應商名稱（例如 gemini、openai、anthropic、pollinations、hf）"),
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
    no_keyring: bool = typer.Option(False, "--no-keyring", help="僅使用本機加密檔，不同步至作業系統金鑰庫"),
) -> None:
    """封印 API 金鑰至本機加密秘鑰庫（PBKDF2 60萬次 + AES-256-GCM，絕不寫入專案資料夾）。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path, use_keyring=not no_keyring)
    is_new_vault = not vault.exists()

    api_key = typer.prompt(f"請輸入 {provider} 的 API 金鑰（畫面不顯示）", hide_input=True)
    password = typer.prompt(
        "請設定秘鑰庫解鎖密碼（至少 4 碼）" if is_new_vault else "請輸入現有秘鑰庫解鎖密碼",
        hide_input=True,
    )
    if is_new_vault:
        confirm = typer.prompt("請再次確認解鎖密碼", hide_input=True)
        if password != confirm:
            console.print(arcane_panel("兩次輸入的解鎖密碼不一致，已取消封印。", title="秘鑰封印取消", tone="crimson"))
            raise typer.Exit(code=1)

    try:
        summary = vault.set_key(provider, api_key, password)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    console.print(
        arcane_panel(
            f"供應商：[soul.gold]{summary.provider}[/soul.gold]（環境變數 `{summary.env_var}`）\n"
            f"金鑰尾碼：[soul.cyan]{summary.masked_last4}[/soul.cyan]\n"
            f"儲存位置：`{vault.vault_path}`（{summary.storage_backend}）\n"
            f"加密規格：PBKDF2-HMAC-SHA256（600,000 次）+ AES-256-GCM\n"
            f"[soul.dim]提示：上課或啟動工作台時加上 `--unlock` 即可輸入密碼於記憶體解鎖，絕不落盤至專案資料夾。[/soul.dim]",
            title="✦ 秘鑰封印完成",
            tone="emerald",
        )
    )


@key_app.command("unlock")
def cmd_key_unlock(
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
) -> None:
    """驗證解鎖密碼並檢視可載入記憶體之秘鑰摘要（啟動 `soul web --unlock` / `soul chat --unlock` 可直接上鎖開機）。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    password = typer.prompt("請輸入秘鑰庫解鎖密碼", hide_input=True)
    try:
        masked = vault.unlock(password)
    except SoulError as exc:
        _handle_soul_error(exc)
        return
    finally:
        vault.clear_memory()

    lines = "\n".join(f"  • `{env}` ➔ [soul.cyan]{tail}[/soul.cyan]" for env, tail in sorted(masked.items()))
    console.print(
        arcane_panel(
            f"解鎖驗證通過！共就緒 [soul.gold]{len(masked)}[/soul.gold] 組秘鑰：\n{lines}\n\n"
            f"[soul.dim]安全原則：明文僅存於執行中行程記憶體，本指令結束已自動清空。[/soul.dim]\n"
            f"上課開機請執行：`soul web <資料夾> --unlock`（或加 `--share` 開啟臨時分享結界）。",
            title="✦ 秘鑰驗證通過",
            tone="arcane",
        )
    )


@key_app.command("list")
def cmd_key_list(
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出遮蔽摘要"),
) -> None:
    """列出已封印的供應商與金鑰末 4 碼（不需密碼，絕不露出明文）。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    items = vault.list_keys()
    if as_json:
        print(
            json.dumps(
                [
                    {
                        "provider": it.provider,
                        "env_var": it.env_var,
                        "masked_last4": it.masked_last4,
                        "storage_backend": it.storage_backend,
                        "updated_at": it.updated_at,
                    }
                    for it in items
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if not items:
        console.print(
            arcane_panel(
                f"秘鑰庫目前為空（位置：`{vault.vault_path}`）。\n請執行 `soul key set gemini` 封印第一組 API 金鑰。",
                title="秘鑰封印庫",
                tone="gold",
            )
        )
        return

    tbl = arcane_table(title=f"✦ 已封印秘鑰清單（{vault.vault_path}）")
    tbl.add_column("供應商", style="bold cyan")
    tbl.add_column("對應環境變數")
    tbl.add_column("金鑰末 4 碼", style="yellow")
    tbl.add_column("儲存層")
    for it in items:
        tbl.add_row(it.provider, it.env_var, it.masked_last4, it.storage_backend)
    console.print(tbl)


@key_app.command("remove")
def cmd_key_remove(
    provider: str = typer.Argument(..., help="要移除的供應商名稱（例如 gemini）"),
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
) -> None:
    """從秘鑰庫與作業系統金鑰庫移除指定供應商金鑰。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    try:
        removed = vault.remove_key(provider)
    except SoulError as exc:
        _handle_soul_error(exc)
        return

    if removed:
        console.print(f"[soul.cyan]✦ 已安全移除 `{provider}` 之加密秘鑰。[/soul.cyan]")
    else:
        console.print(f"[yellow]秘鑰庫中找不到 `{provider}`，未進行異動。[/yellow]")


@key_app.command("rotate")
def cmd_key_rotate(
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
) -> None:
    """更換秘鑰庫解鎖密碼（以全新隨機 Salt 與 Nonce 重新 AES-256-GCM 加密全部金鑰）。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    old_pw = typer.prompt("請輸入目前解鎖密碼", hide_input=True)
    new_pw = typer.prompt("請輸入新的解鎖密碼（至少 4 碼）", hide_input=True)
    confirm = typer.prompt("請再次確認新的解鎖密碼", hide_input=True)
    if new_pw != confirm:
        console.print(arcane_panel("兩次輸入的新密碼不一致，已取消更換。", title="密碼更換取消", tone="crimson"))
        raise typer.Exit(code=1)

    try:
        count = vault.rotate_password(old_pw, new_pw)
    except SoulError as exc:
        _handle_soul_error(exc)
        return
    finally:
        vault.clear_memory()

    console.print(
        arcane_panel(
            f"已使用新解鎖密碼與全新隨機鹽值，重新加密 [soul.gold]{count}[/soul.gold] 組秘鑰！",
            title="✦ 秘鑰庫密碼輪換完成",
            tone="emerald",
        )
    )


@app.command("mcp")
def cmd_mcp(
    workspace: Path = typer.Option(Path("."), "--workspace", "-w", help="授權存取的工作區安全結界根目錄（預設當前目錄）"),
    lang: str = typer.Option("both", "--lang", "-l", help="雙語回應語系：both（中英雙語）| zh | en"),
    transport: str = typer.Option("stdio", "--transport", "-t", help="MCP 傳輸協定：stdio | streamable-http"),
) -> None:
    """啟動 Soul Loop Soul（自循環降靈）官方 MCP Server（供 Antigravity / Claude / Cursor 等 AI 接入）。"""
    from soul_lang.mcp_server.server import run_mcp_server

    run_mcp_server(workspace=workspace, lang=lang, transport=transport)


if __name__ == "__main__":
    app()
