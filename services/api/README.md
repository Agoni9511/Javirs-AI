# Jarvis Python API

桌面助手的**服务端大脑**：LLM、RAG、MCP、多步 Agent 等复杂逻辑放于此。

## 开发

```powershell
# 项目根目录
.\scripts\dev-all.ps1
```

默认监听 `http://127.0.0.1:8765`。

## 配置大模型（DeepSeek 等）

默认模型：**`deepseek-v4-flash`**，兼容 OpenAI Chat Completions。

### 方式 1：环境变量（推荐）

```powershell
$env:JARVIS_LLM_API_KEY = "sk-..."
.\scripts\dev-api.ps1
```

或在 `services/api/.env`（复制 `.env.example`）中填写。

### 方式 2：本地配置文件

```powershell
copy resources\config.local.example.json resources\config.local.json
# 编辑 llm.apiKey、llm.baseUrl、llm.model、api.baseUrl 等
```

两类 URL 说明见 [resources/配置说明.md](../../resources/配置说明.md)。

### 配置优先级

`.env` / 环境变量 > `resources/config.local.json` > `resources/default-config.json`

### 常用 `llm` 字段

| 字段 | 说明 |
|------|------|
| `model` | 当前模型，默认 `deepseek-v4-flash` |
| `models` | 可选模型列表（供后续设置页） |
| `baseUrl` | API 地址，默认 `https://api.deepseek.com` |
| `apiKey` | API 密钥 |
| `temperature` | 采样温度 |
| `maxTokens` | 最大输出 token |
| `systemPrompt` | 系统提示词 |
| `thinkingEnabled` | 是否开启思考模式 |
| `reasoningEffort` | `low` / `medium` / `high`（思考模式时） |
| `enabled` | 设为 `false` 可关闭 LLM |

环境变量前缀：`JARVIS_LLM_*`（见 `.env.example`）。

## MCP + tool calling（M3）

在 `resources/config.local.json` 配置 `mcpServers`（见 `config.local.example.json`）。  
API 启动时会连接各 Server，将工具转为 LLM `tools`；对话中模型通过 **tool calling** 自动调用 MCP。

查看状态：`GET http://127.0.0.1:8765/api/mcp`

## 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 + LLM / MCP 状态 |
| GET | `/api/llm` | 公开 LLM 配置（不含 Key） |
| GET | `/api/mcp` | MCP 连接与工具列表 |
| GET | `/api/debug/trace/latest` | 最近一次 chat/task 性能 span（需 `debug.traceEnabled`） |
| POST | `/api/chat` | 对话，见下方 |

### POST /api/chat

```json
{
  "messages": [
    { "role": "assistant", "content": "你好" },
    { "role": "user", "content": "介绍一下你自己" }
  ]
}
```

响应：

```json
{
  "reply": "...",
  "model": "deepseek-v4-flash"
}
```

### GET /api/debug/trace/latest

返回内存中**最新一条**请求 trace（不持久化）。响应示例：

```json
{
  "traceEnabled": true,
  "trace": {
    "traceId": "tr_abc123",
    "kind": "chat",
    "summary": "帮我查一下…",
    "totalMs": 4200.5,
    "startedAt": 1710000000000,
    "status": "ok",
    "spans": [
      {
        "id": "sp_…",
        "parentId": null,
        "name": "context.build",
        "label": "构建上下文",
        "startMs": 0.2,
        "durationMs": 45.1,
        "status": "ok",
        "attrs": {}
      }
    ]
  }
}
```

`trace` 为 `null` 表示尚无数据。关闭采集：`debug.traceEnabled: false`（见 [配置说明](../../resources/配置说明.md)）。

## 目录

```text
app/
├── config/settings.py    # 配置加载
├── observability/        # 请求级 trace（span + latest store）
├── services/llm.py       # OpenAI 兼容调用
├── services/chat.py      # 编排入口
└── routers/
```
