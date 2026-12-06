<p align="center">
  <img src="https://raw.githubusercontent.com/ShiroSakuraEGS/soul-loop-soul/main/docs/assets/soul-logo.svg" alt="Soul Loop Soul Logo" width="92" />
</p>

<h1 align="center">Soul Loop Soul v0.2</h1>

<p align="center">
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/README.md">繁體中文</a> &nbsp;|&nbsp; <strong>English</strong>
</p>

<p align="center">
  <em>Give a Folder a Soul. Give intelligence a structure. Give structure a life.</em><br/>
  <strong>Turn any folder into a verifiable, portable AI Entity deployable across Local, Cloud, and Embodied Devices.</strong>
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
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SPEC_0.2.md">v0.2 Architecture Spec</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SPEC_0.1.md">v0.1 Language Spec &amp; EBNF</a>
</p>

---

**Soul Loop Soul (`.souls`)** is a deterministic Domain-Specific Language (DSL), runtime architecture, and official MCP Server built for **AI Characters** and **AI Agents**.

Rather than reinventing LLMs or replacing Python, Soul Loop Soul lets human developers, AI character designers, and AI agents discover scattered prompts, personas, model configs, APIs, MCP servers, knowledge documents, and chat memories in an existing folder—then safely transform, organize, and assemble them into persistent, verifiable AI entities.

---

## v0.2 Folder-to-Soul Architecture

**"Any folder can become the birthplace of an AI Entity."**

Soul Loop Soul v0.2 connects a 6-phase Folder-to-Soul pipeline with strict separation between **Soul Entity identity** and **deployment target**:

- **3 Unified Creation Modes (`CreationRequest`)**: `auto` (Mode A), `guided` (Mode B), and `goal_driven` (Mode C) all converge into the same Interpretation, 4-Layer Validation, and Assembly pipeline.
- **Evidence-Based Soul Interpretation (`interpretation/`)**: 5 dedicated analyzers (**Identity / Personality / Knowledge / Capability / Relationship**) tracking `observed`, `inferred`, and `user_defined` origins—preserving `user_override.json` across re-scans.
- **4-Layer Validation & 3-State Approval (`generation/validator.py`)**: Enforces **Syntax → Semantic → Resource → Permission** checks yielding `AUTO_APPROVED`, `USER_APPROVAL_REQUIRED`, or `BLOCKED`.
- **SQLite Persistent Memory & Interactive Runtime (`memory/`, `assembly/`, `runtime/entity_runtime.py`)**: Packages `entity.json`, `main.souls`, `entity.manifest.json`, `knowledge/chunks.json`, and `memory/memory.sqlite` with restart recovery and source citations.
- **Local / Cloud / Embodied Device Adapters (`deployment/`)**: Includes `LocalDeploymentAdapter`, privacy-guarded `CloudDeploymentAdapter`, and `SimulatedDeviceAdapter` with capability whitelisting (`S009` on unauthorized hardware actions) and instant `emergency_stop()`.
- **Unified `SoulCoreAPI`**: Shared identically by `soul create` / `soul deploy` CLI, the 12-tool `soul-mcp` server, and the Python SDK.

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
| `soul init [dir]` | Scaffold a standard project directory and starter `main.souls` |
| `soul parse <file.souls>` | Parse `.souls`, run static safety checks, and inspect Canonical IR (`--json`) |
| `soul discover <folder>` | Run 4-layer read-only discovery, duplicate detection & security scan |
| `soul convert <folder>` | Convert 10+ formats into AI-Readable Markdown, Metadata & index |
| `soul assemble <file.souls>` | Compile and assemble AI Character / Agent specification bundles |
| `soul run <file.souls>` | Execute full pipeline (discover → convert → organize → assemble → verify) |
| `soul chat <name>` | Launch built-in terminal chat (or honestly report missing model/resources) |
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
├── models_engine/       # Gemini/Gemma 4 (5-tier fallback + bulletproof JSON), OpenAI & Ollama adapters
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
