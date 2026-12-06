# Soul Entity 資料模型正式規格（ENTITY_SCHEMA）

定義於 `src/soul_lang/entities/schemas.py`，實現 **Portable Soul Entity**（角色身份、結構化人格、知識、記憶、能力、權限與部署環境徹底分離）。

## 1. 核心原則
1. **Entity Type 四分法**：`character`、`agent`、`character_agent`（同時具備角色互動與任務執行能力）、`composite`。
2. **Personality ≠ System Prompt**：人格以結構化 `PersonalitySpec`（`traits`、`speaking_style`、`values`、`confidence`）保存，執行期再由 `render_system_prompt()` 動態編譯給不同語言模型。
3. **三層來源追蹤（`InferenceOrigin`）**：
   - `observed`：直接從文件證實。
   - `inferred`：依檔案脈絡推導（必附 `EvidenceRef` 與 `confidence`）。
   - `user_defined`：使用者審閱後明確覆寫；重掃資料夾時保留使用者覆蓋值與原始推導，絕不覆蓋遺失。

## 2. 標準 JSON 結構
```json
{
  "entity_id": "soul_a1b2c3d4",
  "schema_version": "0.2.0",
  "name": "HongKong_Literature_Researcher",
  "entity_type": "character_agent",
  "identity": {
    "role": "Literature Researcher",
    "language": "Traditional Chinese",
    "background": [],
    "values": [],
    "personality": {
      "traits": ["理性", "細膩", "重視文本證據"],
      "speaking_style": ["分析清晰", "溫和有條理"],
      "values": ["Evidence_Based", "Intellectual_Honesty"],
      "confidence": {}
    }
  },
  "capabilities": {
    "conversation": true,
    "knowledge_retrieval": true,
    "research": true,
    "tool_execution": false,
    "embodied_actions": false
  },
  "runtime": { "target": "local", "state": "created", "autonomy": "supervised" },
  "governance": { "permission_profile": "restricted", "require_tool_approval": true }
}
```
