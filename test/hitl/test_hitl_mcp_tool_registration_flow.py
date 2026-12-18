# 测试目的：顺着 Toolkit 初始化和工具合并，核对权限检查拿到的 MCP 工具是否就是注册进去的那一个实例。

import asyncio
import inspect

from agentscope.tool import Toolkit
from agentscope.agent import Agent

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


async def main():
    print("========== MCP 工具注册与权限检查流程 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        client = get_mcp_client()

        print("\n========== 第二阶段：检查 Toolkit 初始化 ==========")

        print(inspect.getsource(Toolkit.__init__))

        print("\n========== 第三阶段：检查工具合并方法 ==========")

        method = getattr(Toolkit, "_get_available_tools", None)

        if method:
            print("方法签名：", inspect.signature(method))
            print(inspect.getsource(method))

        print("\n========== 第四阶段：检查 Agent 权限检查流程 ==========")

        for method_name in (
            "_check_permission_impl",
            "_execute_tool_call",
        ):
            method = getattr(agent, method_name, None)

            if method is None:
                print(f"{method_name} 不存在")
                continue

            print(f"\n---------- {method_name} ----------")
            print("签名：", inspect.signature(method))

            try:
                print(inspect.getsource(method))
            except (OSError, TypeError):
                print("无法获取源码")

        print("\n========== 第五阶段：检查 MCP 工具实例 ==========")

        original_tool = await client.get_tool("maps_direction_walking")

        print("原始工具类型：", type(original_tool))
        print("工具名称：", original_tool.name)

        print("\n========== 第六阶段：检查 Toolkit 获取结果 ==========")

        toolkit_tool = await agent.toolkit.get_tool(original_tool.name)

        print("Toolkit 获取结果：", toolkit_tool)
        print("是否为同一个实例：", toolkit_tool is original_tool)

        print("\n========== 检查结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
