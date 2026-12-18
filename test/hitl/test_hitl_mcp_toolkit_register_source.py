# 测试目的：查看 Toolkit 的注册方法、MCPClient.get_tool，以及工具组里实际存放的 MCP 工具类型。

import inspect

from agentscope.tool import Toolkit

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


async def main():
    print("========== Toolkit 工具注册机制源码检查 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        client = get_mcp_client()

        print("Agent 类型：", type(agent))
        print("MCPClient 类型：", type(client))

        print("\n========== 第二阶段：检查 Toolkit 方法 ==========")

        for name in dir(Toolkit):
            if name.startswith("_"):
                continue

            method = getattr(Toolkit, name)

            if not callable(method):
                continue

            print(f"\n---------- Toolkit.{name} ----------")

            try:
                print("签名：", inspect.signature(method))
            except (TypeError, ValueError):
                pass

            try:
                print(inspect.getsource(method))
            except (OSError, TypeError):
                print("无法获取源码")

        print("\n========== 第三阶段：检查 MCPClient.get_tool ==========")

        method = getattr(type(client), "get_tool", None)

        if method is not None:
            print("签名：", inspect.signature(method))
            print(inspect.getsource(method))

        print("\n========== 第四阶段：检查实际 Toolkit 实例 ==========")

        for attr_name, value in vars(agent).items():
            if isinstance(value, Toolkit):
                print("找到 Toolkit 属性：", attr_name)
                print("Toolkit 类型：", type(value))

                print("\nToolkit 实例属性：")
                for key, item in vars(value).items():
                    print(key, "=>", type(item))

                print("\nToolkit ToolGroups：")
                for group in value.tool_groups:
                    print("Group 类型：", type(group))
                    print("Group 名称：", getattr(group, "name", None))
                    print("Group 工具：")

                    for tool in group.tools:
                        print(tool.name, type(tool))

        print("\n========== 检查结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
