# 跨環境部署架構規格（DEPLOYMENT_SPEC）

核心原則：**Soul Entity 與部署環境完全分離**。同一個 `SoulEntity` Package 可以在本機、雲端與實體裝置之間遷移，而不需重新定義身份與人格。

## 1. Local Deployment Adapter（`local.py`）
- 支援 Windows / macOS / Linux 本機運行。
- 離線可用：整合本機知識庫檢索、SQLite 持久記憶與可選 Ollama / LM Studio。

## 2. Cloud Deployment Adapter（`cloud.py`）
- 透過 Provider Adapter 連接 Google Gemini / Gemma 4（強制五層備援鏈 + Reasoning Shield + 防彈 JSON）或 OpenAI。
- 嚴格遵守隱私政策：未經明確授權（`allow_cloud_memory_sync=False`），私人記憶與本機憑證絕不同步至雲端。

## 3. Embodied Device Adapter（`device.py`）
標準介面 `DeviceAdapter`：
- `connect()`、`get_capabilities()`、`receive_event(event)`、`execute_action(action, approved)`、`get_device_state()`、`emergency_stop()`、`disconnect()`

### 硬體安全紅線
1. **能力清單白名單**：AI 絕不可直接發出任意硬體指令；所有動作必須存在於裝置回報的能力清單內且符合安全邊界（如馬達速度、角度範圍）。
2. **未授權動作攔截**：未在 `DeviceGovernanceProfile` 獲准的動作（如預設停用的 `motion`）強制拒絕並回報 `S009`。
3. **緊急停止優先**：觸發 `emergency_stop()` 後立刻鎖定全部致動器並進入安全停止態。
4. v0.2 提供完整 `SimulatedDeviceAdapter` 供無實體硬體時端到端驗證能力註冊、事件接收與受控動作。
