"""Soul Loop Soul 0.1 命令列介面（`soul` CLI，規格書第 22.1 節）。

支援命令：
- `soul init`      建立標準專案目錄結構與範本
- `soul parse`     解析 `.souls` 檔案並檢視 Canonical IR
- `soul discover`  探索資料夾並識別 AI 資源與關聯
- `soul convert`   轉換多格式知識文件為 AI-Readable Markdown 與索引
- `soul assemble`  編譯並組裝 AI Character / Agent 規格包
- `soul run`       完整執行 `.souls` 程式
- `soul chat`      開啟內建互動終端聊天介面（若缺少必要設定則誠實回報缺件）
- `soul status`    查看目前 Runtime 狀態與硬體資源
- `soul stop`      安全停止 Runtime 狀態
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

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

app = typer.Typer(
    name="soul",
    help="Soul Loop Soul（自循環降靈）v0.2 — Give a Folder a Soul. AI Character & Agent DSL CLI",
    no_args_is_help=True,
)
console = Console()


def _handle_soul_error(exc: SoulError) -> None:
    """以美觀且結構化的方式呈現標準 S001–S016 錯誤資訊並以非零結束碼離開。"""
    console.print(Panel(exc.detail.format_human(), title=f"Soul 錯誤 {exc.code.value}", border_style="red"))
    raise typer.Exit(code=1)


@app.command("version")
def cmd_version() -> None:
    """顯示 Soul Loop Soul 目前版本資訊。"""
    console.print(f"[bold cyan]Soul Loop Soul（自循環降靈）[/bold cyan] v{__version__}")
    console.print("[italic]Give intelligence a structure. Give structure a life.[/italic]")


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
    session_id: str = typer.Option("cli_session", "--session", help="對話工作階段 ID（寫入 SQLite 持久化記憶）"),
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
        try:
            rt = SoulEntityRuntime.from_package(pkg_dir, probe_local_models=not offline_preview)
        except SoulError as exc:
            _handle_soul_error(exc)
            return

        adapter = (
            None
            if offline_preview
            else rt.model_registry.select_adapter(
                preferred=rt.entity.model.provider if rt.entity.model.provider != "auto" else None,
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

        model_label = adapter.provider_name if adapter else "OFFLINE_GROUNDED（本機知識檢索模式）"
        if ask:
            turn = rt.chat(ask, session_id=session_id, use_model=not offline_preview)
            console.print(f"[bold magenta]{rt.entity.name} ({turn.model or turn.mode}) > [/bold magenta]{turn.reply}")
            if turn.citations:
                console.print(f"[dim]引用來源：{', '.join(dict.fromkeys(turn.citations))}[/dim]")
            rt.stop()
            return

        console.print(
            Panel(
                f"實體名稱：[bold cyan]{rt.entity.name}[/bold cyan]（{rt.entity.entity_type.value}）\n"
                f"角色定位：{rt.entity.identity.role}\n"
                f"知識片段：{len(rt.knowledge.chunks)} 條｜已累積記憶：{rt.memory.stats()['persistent_count']} 筆（SQLite 持久化）\n"
                f"模型模式：{model_label}\n"
                f"輸入 `/status` 查看狀態、`/exit` 或 `quit` 安全停止並保存記憶。",
                title="Soul Loop Soul v0.2 — 互動對話介面",
                border_style="green",
            )
        )

        while True:
            try:
                user_input = console.input("[bold cyan]你 > [/bold cyan]").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not user_input:
                continue
            if user_input.lower() in {"/exit", "exit", "quit", "停止"}:
                break
            if user_input.lower() == "/status":
                console.print_json(json.dumps(rt.status(), ensure_ascii=False))
                continue

            turn = rt.chat(user_input, session_id=session_id, use_model=not offline_preview)
            console.print(f"[bold magenta]{rt.entity.name} ({turn.model or turn.mode}) > [/bold magenta]{turn.reply}")
            if turn.citations:
                console.print(f"[dim]引用來源：{', '.join(dict.fromkeys(turn.citations))}[/dim]")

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
    """安全送出停止指令並將執行期狀態標記為 STOPPED。"""
    store = RuntimeStateStore()
    snap = store.mark_stopped()
    console.print(Panel(f"Runtime 已安全停止（狀態：`{snap.state}`）。", title="soul stop", border_style="yellow"))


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
        Panel(
            f"實體名稱：[bold]{ent.name}[/bold]（類型：[cyan]{ent.entity_type.value}[/cyan]）\n"
            f"建角模式：{cmode.value}｜部署目標：{dtarget.value}\n"
            f"角色定位：{ent.identity.role}\n"
            f"推導特質：{traits}\n"
            f"證據條數：{len(res.interpretation.attributes)}｜四層驗證狀態：[bold]{res.validation.approval_status.value}[/bold]\n"
            f"Entity Package：`{pkg_dir}`\n\n"
            f"[bold cyan]下一步指令：[/bold cyan]\n"
            f"• 立即開聊（接 Gemini/OpenAI/Ollama）：`soul chat \"{pkg_dir}\"`\n"
            f"• 離線體驗（免 API Key 檢索簡報/文件）：`soul chat \"{pkg_dir}\" --offline-preview`\n"
            f"• 部署或檢查相容環境：`soul deploy \"{pkg_dir}\" --target local|cloud|device`",
            title="Soul Loop Soul v0.2 — Folder-to-Soul 完成",
            border_style="green" if res.validation.valid else "yellow",
        )
    )
    if res.interpretation.questions_for_user:
        console.print("[bold yellow]建議使用者確認的問題：[/bold yellow]")
        for q in res.interpretation.questions_for_user:
            console.print(f"  • {q}")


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
