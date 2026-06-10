"""贾维斯内置 MCP 工具（进程内，无需 npx/bun 子进程）。"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

logger = logging.getLogger(__name__)

BUILTIN_SERVER_ID = "builtin"

CREATE_NEW_CONSOLE = 0x00000010

ToolHandler = Callable[[dict[str, Any]], Awaitable[str] | str]


@dataclass(frozen=True)
class BuiltinToolDef:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: ToolHandler


def _resolve_exe(name: str) -> str | None:
    key = name.strip().lower()
    aliases = {
        "powershell": "powershell.exe",
        "pwsh": "pwsh.exe",
        "cmd": "cmd.exe",
        "wt": "wt.exe",
        "terminal": "wt.exe",
        "explorer": "explorer.exe",
        "notepad": "notepad.exe",
    }
    candidate = aliases.get(key, name)
    return shutil.which(candidate)


def _open_terminal_sync(terminal: str, cwd: str | None) -> str:
    exe = _resolve_exe(terminal)
    if not exe:
        return f"未找到终端程序: {terminal}（请确认已安装并在 PATH 中）"

    work_dir = cwd.strip() if cwd and cwd.strip() else None
    if work_dir and not os.path.isdir(work_dir):
        return f"工作目录不存在: {work_dir}"

    try:
        proc = subprocess.Popen(
            [exe],
            cwd=work_dir,
            creationflags=CREATE_NEW_CONSOLE,
        )
        return json.dumps(
            {
                "status": "ok",
                "action": "open_terminal",
                "terminal": terminal,
                "exe": exe,
                "cwd": work_dir,
                "pid": proc.pid,
            },
            ensure_ascii=False,
        )
    except OSError as e:
        return f"打开终端失败: {e}"


def _run_powershell_sync(command: str, visible: bool, timeout: int) -> str:
    exe = _resolve_exe("powershell") or _resolve_exe("pwsh")
    if not exe:
        return "未找到 powershell.exe 或 pwsh.exe"

    if visible:
        try:
            proc = subprocess.Popen(
                [exe, "-NoProfile", "-Command", command],
                creationflags=CREATE_NEW_CONSOLE,
            )
            return json.dumps(
                {"status": "ok", "action": "run_powershell_visible", "pid": proc.pid},
                ensure_ascii=False,
            )
        except OSError as e:
            return f"启动 PowerShell 失败: {e}"

    try:
        result = subprocess.run(
            [exe, "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=max(1, min(timeout, 120)),
            encoding="utf-8",
            errors="replace",
        )
        output = (result.stdout or result.stderr or "").strip()
        return json.dumps(
            {
                "status": "ok" if result.returncode == 0 else "error",
                "exitCode": result.returncode,
                "output": output or "（无输出）",
            },
            ensure_ascii=False,
        )
    except subprocess.TimeoutExpired:
        return "PowerShell 执行超时"
    except OSError as e:
        return f"PowerShell 执行失败: {e}"


def _launch_app_sync(name: str) -> str:
    raw = name.strip()
    if not raw:
        return "请提供应用名称或路径"

    if os.path.isfile(raw):
        target = raw
    else:
        resolved = _resolve_exe(raw)
        if resolved:
            target = resolved
        else:
            return (
                f"未找到应用: {raw}。可试 powershell、cmd、wt、notepad，或传 exe 完整路径。"
            )

    try:
        if os.name == "nt":
            os.startfile(target)  # noqa: S606
            return json.dumps(
                {"status": "ok", "action": "launch", "target": target},
                ensure_ascii=False,
            )
        proc = subprocess.Popen([target], creationflags=CREATE_NEW_CONSOLE)
        return json.dumps(
            {"status": "ok", "action": "launch", "target": target, "pid": proc.pid},
            ensure_ascii=False,
        )
    except OSError as e:
        return f"启动应用失败: {e}"


def _open_path_sync(path: str) -> str:
    raw = path.strip().strip('"')
    if not raw:
        return "请提供文件或文件夹路径"

    if not os.path.exists(raw):
        return f"路径不存在: {raw}"

    try:
        if os.name == "nt":
            os.startfile(raw)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", raw])
        return json.dumps(
            {"status": "ok", "action": "open_path", "path": raw},
            ensure_ascii=False,
        )
    except OSError as e:
        return f"打开路径失败: {e}"


async def _wrap_sync(fn, **kwargs: Any) -> str:
    return await asyncio.to_thread(fn, **kwargs)


def get_builtin_tools() -> list[BuiltinToolDef]:
    tools: list[BuiltinToolDef] = [
        BuiltinToolDef(
            name="OpenTerminal",
            description=(
                "打开可见的终端窗口（PowerShell / CMD / Windows Terminal）。"
                "用户说「打开 PowerShell/CMD/终端」时优先用此工具。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "terminal": {
                        "type": "string",
                        "enum": ["powershell", "cmd", "wt"],
                        "description": "终端类型",
                    },
                    "cwd": {"type": "string", "description": "可选工作目录"},
                },
                "required": ["terminal"],
            },
            handler=lambda a: _wrap_sync(
                _open_terminal_sync,
                terminal=a.get("terminal", "powershell"),
                cwd=a.get("cwd"),
            ),
        ),
        BuiltinToolDef(
            name="RunPowerShell",
            description="执行 PowerShell。visible=true 弹窗；false 后台执行并返回输出。",
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "PowerShell 命令"},
                    "visible": {"type": "boolean", "description": "是否显示窗口"},
                    "timeout": {"type": "integer", "description": "后台超时秒数，默认 30"},
                },
                "required": ["command"],
            },
            handler=lambda a: _wrap_sync(
                _run_powershell_sync,
                command=a.get("command", ""),
                visible=bool(a.get("visible", False)),
                timeout=int(a.get("timeout", 30)),
            ),
        ),
        BuiltinToolDef(
            name="LaunchApp",
            description="启动应用。别名：powershell、cmd、wt、notepad、explorer；或 exe 路径。",
            parameters={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "应用名或路径"},
                },
                "required": ["name"],
            },
            handler=lambda a: _wrap_sync(_launch_app_sync, name=a.get("name", "")),
        ),
        BuiltinToolDef(
            name="OpenPath",
            description="用资源管理器打开文件夹或文件。",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "绝对路径"},
                },
                "required": ["path"],
            },
            handler=lambda a: _wrap_sync(_open_path_sync, path=a.get("path", "")),
        ),
    ]
    from app.services.builtin_tools.perception import get_perception_builtin_tools
    from app.services.builtin_tools.vision import get_vision_builtin_tools

    tools.extend(get_perception_builtin_tools())
    tools.extend(get_vision_builtin_tools())
    return tools
