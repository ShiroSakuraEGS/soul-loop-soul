# Folder-to-Soul 六階段端到端規格（FOLDER_TO_SOUL_SPEC）

## 統一管線（三種建角模式共用）
無論使用者選擇 **Mode A（Auto）**、**Mode B（Guided）** 或 **Mode C（Goal-Driven）**，一律封裝為統一的 `CreationRequest` 並進入同一條六階段管線：

```text
CreationRequest (auto / guided / goal_driven)
  ↓ Phase 01: Folder Discovery        (唯讀掃描、Magic Bytes、SHA-256、trust_level=untrusted)
  ↓ Phase 02: Soul Interpretation     (五大分析器：Identity/Personality/Knowledge/Capability/Relationship + Evidence)
  ↓ User Review & Override            (展示推導依據、確認問題清單、保存 User-defined 覆寫)
  ↓ Phase 03: Soul Generation         (生成 v0.2 .souls 與 SoulEntity)
  ↓ Phase 04: Four-Layer Validation   (Syntax / Semantic / Resource / Permission + 三態審批)
  ↓ Phase 05: Soul Assembly           (組裝 Portable Soul Entity Package 與 EntityManifest)
  ↓ Phase 06: Soul Runtime & Deploy   (Local / Cloud / Embodied Device 啟動與持續記憶互動)
```

## 不可違反原則
- AI 可以自動生成完整 `.souls`，但**絕不可自行宣布生成程式碼有效**，必須通過 Parser 與四層驗證器。
- 所有掃描檔案預設標記 `trust_level = "untrusted"`，即使被分類為 Character Profile，也不能直接當作高權限系統指令。
- 原始資料夾全程唯讀，所有產物寫入獨立的 Entity Package 輸出目錄。
