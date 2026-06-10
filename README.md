# 贾维斯（Jarvis）

可配置名称的**本机桌面 AI 助手**：Vue 对话界面 + Python 服务端（LLM 编排、MCP 工具、长期记忆、视觉能力）。

```text
浏览器 / 桌面 UI  ──api.baseUrl──►  Python API (:8765)  ──llm.baseUrl──►  DeepSeek 等
                                              │
                                              └── vision（Gemini / 百炼千问，按需）
```

## 功能概览

| 能力 | 说明 |
|------|------|
| 对话 | 多轮聊天，可选「深度思考」；服务端维护 `chat-history` |
| 任务模式 | 异步多步执行，独立任务页与时间线 |
| MCP 工具 | 文件系统、Windows 桌面、微信等（stdio MCP） |
| 内置工具 | 打开终端、截图、**看图 / 生图**（`DescribeImage` / `GenerateImage`） |
| 附图上传 | 输入框旁选图，最多 4 张，单张 ≤10MB |
| 语音朗读 | 多 provider TTS 合成，气泡「朗读」；可选自动朗读 |
| 长期记忆 | 用户/助手记忆 + 情景操作经验（按需注入） |
| 性能追踪 | 设置页 waterfall：最近一次 chat / task 各步骤耗时（内存，不持久化） |

主对话模型默认 **DeepSeek**；看图、生图由模型**主动调用**视觉 builtin（可配 Gemini 或阿里云百炼千问），见 [接入视觉模型需求文档](docs/接入视觉模型需求文档.md)。

## 环境要求

- **Windows 10/11**（当前脚本与 MCP 以 Windows 为主）
- **Python 3.10+**
- **Node.js 18+**（前端与部分 MCP 需要 `npx`）
- 可选：**Rust**（仅 Tauri 桌面打包时需要）
- 可选：**Bun**（微信 MCP）

## 快速开始

### 1. 克隆与依赖

```powershell
git clone https://github.com/你的用户名/Jarvis.git
cd Jarvis

# 前端（仅需一次）
cd apps\desktop
npm install
cd ..\..

# Python 虚拟环境会在首次启动脚本时自动创建
```

### 2. 配置 API Key（必做）

**不要提交** `resources/config.local.json`（已在 `.gitignore` 中忽略）。

```powershell
copy resources\config.local.example.json resources\config.local.json
```

编辑 `config.local.json`，至少填写：

```json
{
  "llm": {
    "apiKey": "你的-DeepSeek-API-Key"
  },
  "vision": {
    "enabled": true,
    "provider": "qwen",
    "apiKey": "你的-百炼或-Gemini-Key"
  }
}
```

也可用环境变量（优先级更高）：

```powershell
$env:JARVIS_LLM_API_KEY = "sk-..."
$env:DASHSCOPE_API_KEY = "sk-..."   # 百炼视觉
# 或 $env:GEMINI_API_KEY = "..."
```

配置说明详见 [resources/配置说明.md](resources/配置说明.md)。

### 3. 启动

**最简单**：双击项目根目录 **`启动贾维斯.bat`**（会开 API 窗口并打开浏览器）。

或 PowerShell：

```powershell
.\scripts\dev-all.ps1              # API + 浏览器（默认）
.\scripts\dev-all.ps1 -Mode Desktop  # API + Tauri 窗口（需 Rust）
.\scripts\dev-api.ps1                # 仅 API → http://127.0.0.1:8765
.\scripts\dev-ui.ps1                 # 仅前端（需 API 已运行）
```

- 前端开发地址：http://localhost:1420  
- API 健康检查：http://127.0.0.1:8765/health  
- MCP 状态：http://127.0.0.1:8765/api/mcp  
- 最近请求 trace（调试）：http://127.0.0.1:8765/api/debug/trace/latest  

> 只保留**一个** Jarvis-API 窗口；端口占用时可运行 `.\scripts\stop-api-port.ps1`。

### 4. MCP（可选）

在 `config.local.json` 的 `mcpServers` 中配置（示例见 `config.local.example.json`）。  
Windows 上若报找不到 `npx`/`bun`，请写**可执行文件完整路径**。

## 配置要点

| 配置项 | 作用 | 默认 |
|--------|------|------|
| `api.baseUrl` | 前端连本机 Python | `http://127.0.0.1:8765` |
| `llm.baseUrl` | Python 连大模型厂商 | `https://api.deepseek.com` |
| `llm.model` | 主对话模型 | `deepseek-v4-flash` |
| `vision.*` | 视觉服务（与 llm 分离） | 见 `default-config.json` |
| `debug.traceEnabled` | 设置页性能 waterfall | `true` |

`config.local.json` 会与 `default-config.json` **合并**，本地可只写需要改的字段。

## 项目结构

```text
Jarvis/
├── apps/desktop/          # Vue 3 + Vite（可选 Tauri）
├── services/api/          # FastAPI、Agent、MCP、记忆、视觉
├── resources/             # default-config、配置说明、示例 config
├── scripts/               # dev-all、dev-api、dev-ui、停端口
├── docs/                  # 开发文档、视觉接入说明
└── 启动贾维斯.bat
```

## 文档

| 文档 | 内容 |
|------|------|
| [docs/项目开发文档.md](docs/项目开发文档.md) | 架构、API、记忆、性能追踪（§15）、里程碑 |
| [docs/接入视觉模型需求文档.md](docs/接入视觉模型需求文档.md) | Gemini / 百炼视觉配置 |
| [resources/配置说明.md](resources/配置说明.md) | 配置字段与环境变量 |
| [services/api/README.md](services/api/README.md) | API 与 MCP 接口 |
| [apps/desktop/README.md](apps/desktop/README.md) | 前端说明 |

## 上传到 GitHub 请注意

以下内容**切勿提交**（已在 `.gitignore` 中，推送前请 `git status` 确认）：

- `resources/config.local.json`（含真实 API Key）
- `services/api/.env`、`apps/desktop/.env`
- `services/api/data/`（聊天记录、记忆、上传图片等）

若 Key 曾误提交，请在厂商控制台**轮换密钥**，并清理 Git 历史或新建私有仓库。





## 常见问题

**发送提示连不上 API**  
先确认 Jarvis-API 窗口在跑，浏览器访问 http://127.0.0.1:8765/health 为 `ok`。

**选图后无反应 / 无上传请求**  
刷新前端（F5）；图片按钮应使用原生文件选择（`<label>` 关联 input）。仍失败请看 F12 → Network 是否有 `POST /api/media/upload`。

**MCP 连不上**  
查看 http://127.0.0.1:8765/api/mcp 的 `errors`；检查 `command` 路径与 Node/Bun 是否在 PATH 中。

**视觉生图报错**  
`qwen-image-*` 与 `wan*` 走不同 API，见 [接入视觉模型需求文档](docs/接入视觉模型需求文档.md)；确认模型已在百炼控制台开通。

## 许可证

未指定开源许可证前，默认保留所有权利。若你 fork 自用，请勿将含密钥的配置文件推送到远程仓库。
