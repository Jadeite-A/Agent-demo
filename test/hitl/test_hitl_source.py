# 测试目的：在已安装的 AgentScope 2.0.13 源码中定位人工确认相关符号，并核对 Agent.reply_stream 的签名。

from pathlib import Path
import inspect

import agentscope
from agentscope.agent import Agent


# 1. 定位当前虚拟环境中的 AgentScope 源码
package_dir = Path(agentscope.__file__).parent

print("=" * 60)
print("AgentScope 版本与源码位置")
print("=" * 60)
print("版本：", agentscope.__version__)
print("源码目录：", package_dir)


# 2. 搜索 HITL 相关类名和关键字段
keywords = [
    "RequireUserConfirmEvent",
    "UserConfirmResultEvent",
    "ConfirmResult",
    "confirm_results",
    "confirmed",
    "RequireExternalExecutionEvent",
]

print("\n" + "=" * 60)
print("HITL 源码搜索")
print("=" * 60)

for file_path in package_dir.rglob("*.py"):
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        continue

    matched = [
        index
        for index, line in enumerate(lines)
        if any(keyword in line for keyword in keywords)
    ]

    if not matched:
        continue

    print(f"\n文件：{file_path.relative_to(package_dir)}")

    # 合并相邻的匹配位置，避免重复打印
    selected = set()
    for index in matched:
        selected.update(range(max(0, index - 3), min(len(lines), index + 4)))

    for index in sorted(selected):
        print(f"{index + 1:4}: {lines[index]}")


# 3. 检查 Agent.reply_stream 的签名和源码位置
print("\n" + "=" * 60)
print("Agent.reply_stream")
print("=" * 60)

print("签名：", inspect.signature(Agent.reply_stream))

try:
    print("源码文件：", inspect.getsourcefile(Agent.reply_stream))
    print("源码起始行：", inspect.getsourcelines(Agent.reply_stream)[1])
except (OSError, TypeError) as exc:
    print("无法读取源码：", exc)
