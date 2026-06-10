# 桌面应用

Tauri 2 + Vue 3。对话 UI 通过 HTTP 调用 `services/api`（默认 `http://127.0.0.1:8765`）。

## 启动

### 推荐：API + 浏览器 UI

在项目根目录：

```powershell
.\scripts\dev-all.ps1
```

### 分步

终端 1：

```powershell
.\scripts\dev-api.ps1
```

终端 2：

```powershell
.\scripts\dev-ui.ps1
```

浏览器：http://localhost:1420

### 桌面窗口（需 Rust）

```powershell
.\scripts\dev-desktop.ps1
```

需先启动 Python API，否则发送消息会提示无法连接服务端。

## 配置

`resources/default-config.json` 中 `api.baseUrl` 指向 Python 服务地址。

## 结构

```text
src/views/ChatView.vue
src/views/SettingsView.vue   # 设置页（含「性能追踪」waterfall）
src/components/settings/TraceWaterfallPanel.vue
src/components/chat/
src/api/client.ts          # POST /api/chat、GET /api/debug/trace/latest
src/stores/chat.ts
```
