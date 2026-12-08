# Soul Loop Soul（自循環降靈）0.3 架構規格

> **讓創造力擁有靈魂，讓智能擁有可能。**
> *Giving Creativity a Soul. Giving Intelligence Possibilities.*

本文件定義 **Soul Loop Soul 0.3** 新增之三大核心能力：

---

## 1. 函數式 `.souls` 架構自更新引擎（Schema Evolution）

當程式代碼升級至最新架構（例如新增 `HARNESS`、Pollinations Flux、`SECURITY`、`DEPLOY`），舊專案的 `.souls` 與 `.soul_package/entity.json` 可透過不可變純函數管線安全演進：

```text
source -> detect_dialect -> compile_ir -> inspect_souls_architecture -> evolve_ir -> emit_ir -> validate_ir -> (backup & commit)
```

### 核心特性
- **純函式、零副作用**：`inspect_souls_architecture()`、`evolve_ir()`、`upgrade_souls_source()` 皆為純函式，回傳全新 `SoulIR` 與升級摘要，不更動原物件。
- **絕不覆寫使用者心血**：既有角色設定、性格、說話風格、目標以及已關閉的 Harness 權限（例如 `網頁創作 = 否`）完整保留，只補齊缺失的 0.3 區塊並更新架構版本至 `0.0.3`。
- **先驗證、先備份、再寫入**：`upgrade_souls_project()` 寫回磁碟前強制先通過 `compile_ir` 與 `validate_ir`，並自動建立 `.bak.<timestamp>` 備份檔，同時同步 `.soul_package/entity.json`。

### CLI 與 Python 呼叫方式
```bash
# 預覽升級差異（不寫檔）
soul upgrade ./my_project --dry-run

# 自動升級並備份原檔（同時同步 entity.json）
soul upgrade ./my_project

# 升級並順便轉為英文或精靈語加密封印
soul upgrade ./my_project --to en
soul upgrade ./my_project --to elvish --key "my-rune-secret"
```

```python
from soul_lang import upgrade_souls_source, upgrade_souls_project

# 純函式記憶體演進
res = upgrade_souls_source(old_souls_code)
print(res.changes)
print(res.upgraded_code)

# 專案資料夾安全自更新
results = upgrade_souls_project("./my_project", dry_run=False)
```

---

## 2. Pollinations.ai Flux 生圖引擎

`Harness` 生圖引擎正式整合 **[Pollinations.ai](https://pollinations.ai/)**，免申請付費金鑰即可透過 `FLUX` 模型生成高品質視覺圖像，同時保留選用 `POLLINATIONS_API_KEY` Bearer Token 提升穩定度與額度。

### `.souls` 設定方式
```souls
能力擴展：
    網頁創作 = 是
    網頁預覽 = 是
    生圖 = 是
    生圖引擎 = POLLINATIONS   # 支援 POLLINATIONS | FLUX | AUTO
    風格模式 = 角色型
```

### 供應商自動路由順序
1. 若 `.souls` 指定 `生圖引擎 = POLLINATIONS`：直接呼叫 Pollinations.ai Flux（偵測到 `POLLINATIONS_API_KEY` 自動附帶 Bearer 授權，無金鑰走免費 Flux）。
2. 若指定 `FLUX` 或 `AUTO`：優先偵測專屬 Flux 金鑰（`HF_TOKEN` → `BFL_API_KEY` → `TOGETHER_API_KEY` → `FAL_KEY` → `REPLICATE_API_TOKEN` → `POLLINATIONS_API_KEY`）；若皆未設定且允許免費後援，自動切換為 **Pollinations.ai 免費 Flux**。
3. 自動對 `image.pollinations.ai/prompt/...` 與 `gen.pollinations.ai/image/...` 進行容錯備援，並嚴格檢驗 `Content-Type: image/*`。

---

## 3. 三方言雙向無損互轉 × 精靈語（Elvish Glyph）符號加密語言

透過 **Canonical IR**，Soul Loop Soul 0.3 支援三種第一級方言雙向互轉：

| 方言代碼 | 說明 | 可直接編譯執行 |
|---|---|---|
| `zh` | 繁體中文敘事語法（`從「...」建立靈魂。`、`能力擴展：`） | ✅ |
| `en` | 英文標準語法（`CREATE SOUL FROM "..."`、`HARNESS:`） | ✅ |
| `elvish` | **靈紋精靈語**（`✧ ᛟ`、`⟡ ᚲ`、`⌘ ᚺ:`、`☉ ᛊ`、`❖ ᛉ`） | ✅ |
| `elvish_sealed` | **精靈語加密封印**（PBKDF2-HMAC-SHA256 + CTR + HMAC-SHA256 符文碑文） | ✅（提供 `--key` / `decryption_key`） |

### 靈紋精靈語（Readable Elvish）範例
```souls
✧ ᛟ "Aethel_Soul"
    ⟡ ᚲ "./workspace"
    ◈ ᛗ:
        ᛗ·ᚨ
    ⌘ ᚺ:
        ᚺ·ᚹ = ᛇ
        ᚺ·ᛈ = ᛇ
        ᚺ·ᛁ = ᛇ
        ᚺ·ᛖ = ᚺ·ᛈᛚ
        ᚺ·ᛒ = ᚺ·ᛊ
    ⛨ ᛊ:
        ⛨·ᚠ = ⛨·ᚱ
        ⛨·ᛖ = ⛨·ᚨ
        ⛨·ᚲ = ⛨·⊘
    ☽ ᚳ "Aiko"
❖ ᛉ
```

### 精靈語加密封印（Sealed Elvish Cipher）安全設計
- **金鑰衍生**：`PBKDF2-HMAC-SHA256`（120,000 次迭代 + 128-bit 隨機 Salt）。
- **加密與防竄改**：`SHA-256 CTR` 串流加密 + `HMAC-SHA256` 認證標籤（Encrypt-then-MAC），任何單一符文遭竄改或密鑰錯誤都會立即被攔截並拋出 `S009`。
- **16 符文精靈字母表**：`ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊ`（每個位元組編碼為兩個古符文，呈現為星紋咒文碑文）。

### CLI 指令速查
```bash
# 中文 ⇄ 英文自動互轉
soul transpile main_zh.souls --to en -o main_en.souls
soul transpile main_en.souls --to zh -o main_zh.souls

# 轉為可讀精靈語（可直接執行）
soul transpile main_zh.souls --to elvish -o main_elvish.souls

# 加密封印為精靈語密文
soul transpile main_zh.souls --to elvish --key "my-secret-rune" -o secret.souls

# 解封並轉回中文或英文
soul unseal secret.souls --key "my-secret-rune" --to zh -o restored_zh.souls
```
