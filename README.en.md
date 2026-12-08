<p align="center">
  <img src="https://raw.githubusercontent.com/ShiroSakuraEGS/soul-loop-soul/main/docs/assets/soul-logo.svg" alt="Soul Loop Soul Logo" width="92" />
</p>

<h1 align="center">Soul Loop Soul</h1>

<p align="center">
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/README.md">繁體中文</a> &nbsp;|&nbsp; <strong>English</strong>
</p>

<p align="center">
  <em>Giving Creativity a Soul. Giving Intelligence Possibilities.</em><br/>
  <strong>Turn any folder into a verifiable, portable AI Character or AI Agent across Local, Web Studio, Colab, Cloud, and Devices.</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/soul-loop-soul/"><img src="https://img.shields.io/pypi/v/soul-loop-soul?color=22D3EE&label=PyPI" alt="PyPI Version" /></a>
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-818CF8.svg" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB.svg" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Parser-LALR(1)%20Zero--Conflict-34D399.svg" alt="LALR(1)" />
</p>

<p align="center">
  <a href="https://shirosakuraegs.github.io/soul-loop-soul/">Interactive Website</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/releases/latest/download/soul.exe">Direct Download soul.exe (Windows)</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/MCP_GUIDE.md">Official MCP Guide</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SPEC_0.3.md">Language &amp; Architecture Spec (0.3)</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/CHANGELOG.md">Changelog</a>
</p>

---

**Soul Loop Soul (`.souls`)** is a deterministic Domain-Specific Language (DSL), runtime architecture, and official MCP Server built for **AI Characters** and **AI Agents**.

Rather than reinventing LLMs or replacing Python, Soul Loop Soul lets human developers, AI character designers, and AI agents discover scattered prompts, personas, model configs, APIs, MCP servers, knowledge documents, and chat memories in an existing folder—then safely transform, organize, and assemble them into persistent, verifiable AI entities.

---

## Folder-to-Soul Adaptive Architecture (v0.3.5)

**"Any folder can become a verifiable, safety-judged, shareable AI Character."**

Soul Loop Soul connects an end-to-end Folder-to-Soul pipeline with a tri-dialect styled CLI (`summon`/`召喚`/`⟡ᚲ`, `descend`/`降臨`/`☽ᚹ`, `seal`/`封印`/`⛨ᚲ`, `rewrite`/`改寫`/`⚘ᛖ`, `judge`/`審判`/`⚖ᛃ`, `transmute`/`轉換`/`⇌ᛏ`, `revert`/`反轉`/`↺ᛉ`, `manifest`/`現世`/`⟐ᛞ`, `authority`/`權能`/`⛓ᛘ`, `loop`/`自循環`/`∞ᚱ`, `adapt`/`自適應`/`⌖ᛞ`, `ascend`/`升階`/`✧ᚢ`):

- **AI Safety Judgment Engine (`soul judge` / `soul 審判` / `soul ⚖ᛃ`)**: Driven by an embedded `SKILL.md` ([docs/SOUL_JUDGMENT_SKILL.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SOUL_JUDGMENT_SKILL.md)) grounded in **15 academic studies on companion AI harms (P01–P15) across 8 harm dimensions (D1–D8, 89 matrix cells)**—with sincere gratitude to the literature synthesis contributors and original researchers. Generates an enforceable `01_審判規範.md` norm document and injects guardrails directly into the entity's system prompt.
- **AES-256-GCM Encrypted Key Vault (`soul seal` / `soul 封印` / `soul ⛨ᚲ`)**: Protects API keys via `PBKDF2-HMAC-SHA256` (600,000 iterations) + `AES-256-GCM` in `~/.soul/keys.enc` (with OS keyring and Google Colab Secrets support).
- **Education Persona Rewrite & 4-Category Trial Gate (`soul rewrite --profile edu` / `soul 改寫` / `soul ⚘ᛖ`)**: Audits folder topics, outdated data (>3 years), cultural sensitivity, and unclear sources, locks teacher edits in `00_角色設定.md`, and enforces 4 automatic trial checks (`S019`) before public sharing.
- **Classroom Quick Share (`soul descend --share` / `soul 降臨` / `soul ☽ᚹ`)**: Spins up a Cloudflare Quick Tunnel with terminal & projection SVG QR codes, strict guest chat-only isolation, access codes, rate limiting, and 7-day auto-purging anonymous guest logs (including Google Colab `bot.launch_web(share=True)`).

---

## Key Features

1. **Bilingual Deterministic Syntax & Canonical IR**:
   - Supports **English (Mode B)**, **Chinese (Mode A)**, and **Mixed Syntax (Mode C)** with deterministic normalization.
   - Powered by a **zero-conflict Lark LALR(1) + Indenter** grammar: Chinese and English programs compile into the exact same Canonical IR.
2. **4-Layer Hybrid Discovery Engine (*Structure Before Intelligence*)**:
   - **Layer 1**: Magic Bytes / MIME detection & streaming SHA-256 duplicate detection.
   - **Layer 2**: Deterministic pattern matching for `MODEL`, `API`, `MCP`, `SYSTEM_PROMPT`, `CHARACTER`, `AGENT`, `KNOWLEDGE`, `MEMORY`, `WORKFLOW`, and `CODE`.
   - **Layer 3**: Offline rules first; optional LLM refinement only for low-confidence text files.
   - **Layer 4**: Cross-file relationship graph distinguishing explicit references from inferred structural links.
3. **10+ Document Formats to AI-Readable Markdown**:
   - Converts `TXT`, `MD`, `PDF` (page-preserved), `DOCX` (headings & tables), `HTML`, `CSV/TSV`, `JSON`, `YAML`, `XLSX`, `PPTX`, and `XML`.
   - Preserves all originals under `original/` and generates `converted/*.md`, `metadata/*.json`, `document_index.json`, and `knowledge_index.md`.
4. **Safe-by-Default Security Wards**:
   - Enforces `READ → ANALYZE → COPY → ORGANIZE → VERIFY` (SHA-256 verified); originals are never moved, overwritten, or deleted.
   - Automatically detects and redacts plaintext API keys (`[REDACTED:...]`), flags prompt injection patterns, and blocks untrusted scripts by default (`S016`).
5. **Official Bilingual MCP Server (`soul-mcp`)**:
   - Allows **Antigravity, Claude Desktop, Cursor, Windsurf**, and any MCP client to discover folders, forge verified `.souls` blueprints, validate syntax, and dry-run summon entities within a sealed `--workspace` boundary (`--lang both | zh | en`).
6. **Multi-Provider Model Engine & Bounded Loop Runtime**:
   - Supports Google Gemini / Gemma 4 (5-tier fallback chain, Reasoning Shield, bulletproof JSON repair & prose degradation), OpenAI, and local Ollama.
   - 15-state `LoopState` controller with strict termination caps (`S014`) and honest missing-resource reporting before chat launch.

---

## Installation

### Option A: Install from PyPI (Recommended, Python 3.11+)

```bash
# Core package (language compiler, discovery, soul-mcp, text formats)
pip install soul-loop-soul

# Full package (+ PDF/DOCX/XLSX/PPTX parsers & Gemini/OpenAI adapters)
pip install "soul-loop-soul[all]"
```

### Option B: Standalone Windows Executable (No Python Required)

Direct download: [**Download `soul.exe`**](https://github.com/ShiroSakuraEGS/soul-loop-soul/releases/latest/download/soul.exe)

```powershell
.\soul.exe version
.\soul.exe parse examples\main_en.souls
.\soul.exe run examples\main_en.souls --offline
```

### Option C: Connect Any AI Client via Official MCP Server

Add to your MCP client configuration (Antigravity / Claude Desktop / Cursor):

```json
{
  "mcpServers": {
    "soul-loop-soul": {
      "command": "soul-mcp",
      "args": ["--workspace", "./", "--lang", "en"]
    }
  }
}
```

See [docs/MCP_GUIDE.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/MCP_GUIDE.md) for all 8 Resources, 12 Tools, and 4 Prompts.

---

## Quick Start (Runs Completely Offline)

Example `.souls` program (`examples/main_en.souls`):

```text
PROJECT "My_AI_Character"

    DISCOVER "./sample_ai_project"
    ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.
    GENERATE RESOURCE REPORT.

    CONVERT ALL SUPPORTED DOCUMENTS.
    FORMAT:
        MARKDOWN
    PRESERVE ORIGINAL FILES.

    ORGANIZE ALL RESOURCES.

    CREATE CHARACTER "Aiko"
    IDENTITY:
        type = "AI Virtual Character"
    PERSONALITY:
        traits = ["Gentle", "Curious", "Playful"]
    LANGUAGE:
        "Traditional Chinese"

    VERIFY CHARACTER.
    VERIFY KNOWLEDGE BASE.
    OPEN CHAT "Aiko"

END
```

Run from your terminal:

```bash
soul init ./My_Soul_Project
soul parse examples/main_en.souls
soul discover examples/sample_ai_project --report ./resource_report.md
soul run examples/main_en.souls --offline
soul status
soul chat Aiko --offline-preview
```

---

## CLI Commands

| Command | Description |
|---|---|
| `soul open <folder>` | Adaptive folder entry (auto-create + convert + classify, or Run / Guided Edit / Safe Delete) |
| `soul web <target>` | Launch built-in Web Studio UI & REST API with automatic in-memory API key binding |
| `soul create <folder>` | Build a Portable Soul Entity Package with chosen mode and deployment target |
| `soul deploy <pkg>` | Check compatibility or deploy to Local / Cloud / Device simulator |
| `soul init [dir]` | Scaffold a standard project directory and starter `main.souls` |
| `soul parse <file.souls>` | Parse `.souls`, run static safety checks, and inspect Canonical IR (`--json`) |
| `soul discover <folder>` | Run 4-layer read-only discovery, duplicate detection & security scan |
| `soul convert <folder>` | Convert 10+ formats into AI-Readable Markdown, Metadata & index |
| `soul assemble <file.souls>` | Compile and assemble AI Character / Agent specification bundles |
| `soul run <file.souls>` | Execute full pipeline (discover → convert → organize → assemble → verify) |
| `soul chat <target>` | Launch built-in terminal chat (supports `--offline-preview` and `--auto-api`) |
| `soul status` / `soul stop` | Inspect or cleanly stop runtime state |
| `soul mcp` / `soul-mcp` | Launch the official MCP Server (`--workspace`, `--lang both\|zh\|en`) |

---

## Architecture (`src/soul_lang/`)

```text
src/soul_lang/
├── errors.py            # Standard S001–S016 error codes & 6-field diagnostics
├── language/            # Layer 1: Normalizer, zero-conflict LALR(1) grammar, AST, IR & semantic validator
├── security/            # Safe-by-Default workspace wards, Secret redaction & Prompt Injection guard
├── discovery/           # 4-layer hybrid resource discovery & relationship graph
├── transform/           # 10+ format conversion to AI-Readable Markdown & indexing
├── organize/            # Safe Copy + SHA-256 verified organizer, manifest & report generator
├── models_engine/       # Gemini/Gemma 4 (4-tier fallback + bulletproof JSON), OpenAI & Ollama adapters
├── mcp_server/          # Official MCP Server (8 Resources, 7 Tools, 4 bilingual Prompts)
├── runtime/             # 15-state Loop controller, resource orchestrator & state persistence
└── cli.py               # Typer + Rich CLI
```

---

## Development & Tests

```bash
pip install -e ".[all,dev]"
pytest -v
```

## License

Released under the [MIT License](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/LICENSE).
