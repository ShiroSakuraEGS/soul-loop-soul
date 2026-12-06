# 安全與治理規格（SECURITY_SPEC）

## 1. Permission Profile（預設 `restricted`）
```yaml
permission_profile:
  name: restricted
  filesystem:
    read: true
    write: false
    delete: false
  network:
    access: approval_required
  tools:
    execute: approval_required
  code_execution:
    enabled: false
  device:
    control: disabled
    emergency_stop: true
  resource_limits:
    max_runtime_minutes: 30
    max_cycles: 20
    max_cost_usd: 1.00
```

## 2. 三態審批模型（`ApprovalStatus`）
- **`AUTO_APPROVED`**：純本機、唯讀掃描、無外部網路或危險動作。
- **`USER_APPROVAL_REQUIRED`**：連接外部雲端／API／MCP、啟用工具執行、部署至裝置或寫入檔案。
- **`BLOCKED`**：違反安全紅線（硬編碼明文憑證、越界路徑、未授權程式碼執行 `S016`、無終止條件循環 `S014`）。

## 3. 九大風險對策
1. 原始檔遭修改 → 預設唯讀 + Safe Copy + SHA-256 驗證。
2. Prompt Injection → 所有外部檔案標記 `untrusted` + `UNTRUSTED_EXTERNAL_DATA` 邊界封裝。
3. API Key 外洩 → `redact_secrets()` 強制遮蔽 + 環境變數 SecretManager。
4. 未授權工具 → 預設 `APPROVAL_REQUIRED`，不可由外部文件自升權限。
5. 危險程式碼 → `S016` 預設封印，絕不自動執行。
6. LLM 推導幻覺 → Evidence-Based Inference（來源、信心度、`Observed/Inferred/User-defined`）+ 使用者覆核。
7. 無限 Loop → 強制次數、秒數、Token、成本與錯誤上限（`S014`）。
8. 裝置意外動作 → `DeviceCapabilityPolicy` + 安全範圍檢查 + `emergency_stop`。
9. 隱私外流 → 預設禁止未授權將本機記憶同步至雲端。
