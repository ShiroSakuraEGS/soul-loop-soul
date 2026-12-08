# Soul Loop Soul Windows 免安裝單檔執行檔（soul.exe）打包腳本
# 用法：在專案根目錄執行 `./scripts/build_exe.ps1`

# PyInstaller 會將進度 INFO 輸出至 stderr，故以 $LASTEXITCODE 明確判斷是否失敗
$ErrorActionPreference = "Continue"

Write-Host "==> 開始打包 Soul Loop Soul Windows 獨立執行檔 (dist/soul.exe)..." -ForegroundColor Cyan

$IconArgs = @()
if (Test-Path "docs/assets/soul-icon.ico") {
    $IconArgs = @("--icon", "docs/assets/soul-icon.ico")
}

# 排除本機環境可能安裝的大型非必要套件，保持 soul.exe 體積輕巧與啟動迅速
$Excludes = @(
    "torch", "torchaudio", "torchvision", "transformers",
    "scipy", "sklearn", "scikit-learn", "matplotlib", "seaborn", "pandas", "numpy",
    "spacy", "thinc", "blis", "chromadb", "faiss", "langchain", "langchain_core",
    "langchain_community", "langchain_chroma", "cv2", "PIL", "tkinter", "customtkinter",
    "PyQt5", "PyQt6", "PySide6", "IPython", "jupyter", "notebook", "pytest",
    "sympy", "wordcloud", "web3", "eth_account", "pymupdf", "fitz"
)

$ExcludeArgs = @()
foreach ($mod in $Excludes) {
    $ExcludeArgs += "--exclude-module"
    $ExcludeArgs += $mod
}

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --console `
    --name soul `
    --paths src `
    --add-data "src/soul_lang/language/grammar.lark;soul_lang/language" `
    --add-data "src/soul_lang/judgment/SKILL.md;soul_lang/judgment" `
    --collect-submodules lark `
    --collect-data lark `
    --collect-submodules mcp `
    --collect-submodules keyring `
    --collect-submodules soul_lang.cli `
    --collect-submodules soul_lang.judgment `
    --hidden-import cryptography.hazmat.primitives.ciphers.aead `
    --hidden-import soul_lang.cli `
    --hidden-import soul_lang.language.parser `
    --hidden-import soul_lang.discovery.engine `
    --hidden-import soul_lang.transform.converter `
    --hidden-import soul_lang.organize.organizer `
    --hidden-import soul_lang.models_engine.gemini_adapter `
    --hidden-import soul_lang.models_engine.openai_adapter `
    --hidden-import soul_lang.models_engine.ollama_adapter `
    --hidden-import soul_lang.mcp_server.server `
    --hidden-import soul_lang.security.vault `
    --hidden-import soul_lang.share.manager `
    --hidden-import soul_lang.share.tunnel `
    --hidden-import soul_lang.share.qr `
    --hidden-import soul_lang.design.auditor `
    --hidden-import soul_lang.design.edu_designer `
    --hidden-import soul_lang.design.trial_runner `
    @IconArgs `
    @ExcludeArgs `
    scripts/soul_entrypoint.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 打包失敗，結束碼：$LASTEXITCODE"
}

$ExePath = Resolve-Path "dist/soul.exe"
$SizeMB = [math]::Round((Get-Item $ExePath).Length / 1MB, 2)
Write-Host "==> 打包完成：$ExePath ($SizeMB MB)" -ForegroundColor Green
