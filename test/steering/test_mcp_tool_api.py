# 测试目的：查看 Toolkit 上获取和调用工具的公开方法，确认 MCP 工具从注册到执行的入口。
import inspect

from agentscope.tool import Toolkit

print("========== Toolkit 方法检查 ==========")

for name in dir(Toolkit):
    if any(
        keyword in name.lower()
        for keyword in ["call", "execute", "invoke", "tool"]
    ):
        method = getattr(Toolkit, name)

        if callable(method):
            try:
                print(f"\n方法：{name}")
                print(f"签名：{inspect.signature(method)}")
            except (TypeError, ValueError):
                pass