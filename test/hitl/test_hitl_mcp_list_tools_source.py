# 测试目的：查看 MCPClient.list_tools 的实现和缓存，确认连续两次获取到的工具是不是同一对象。
import asyncio
import inspect

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


async def main():
    print("========== MCPClient.list_tools 源码检查 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        client = get_mcp_client()

        print("\n========== 第二阶段：检查 list_tools ==========")

        method = type(client).list_tools

        print("方法签名：", inspect.signature(method))
        print(inspect.getsource(method))

        print("\n========== 第三阶段：检查 MCPClient 相关属性 ==========")

        for name, value in vars(client).items():
            print(name, "=>", type(value), repr(value)[:300])

        print("\n========== 第四阶段：连续获取两次工具 ==========")

        tools_first = await client.list_tools()
        tools_second = await client.list_tools()

        first_tool = next(
            tool for tool in tools_first
            if tool.name == "mcp__amap_maps__maps_direction_walking"
        )

        second_tool = next(
            tool for tool in tools_second
            if tool.name == "mcp__amap_maps__maps_direction_walking"
        )

        print("第一次获取类型：", type(first_tool))
        print("第二次获取类型：", type(second_tool))
        print("两次是否为同一实例：", first_tool is second_tool)

        print("\n========== 第五阶段：检查 MCPClient 工具缓存 ==========")

        for name in dir(type(client)):
            if "tool" not in name.lower():
                continue

            value = getattr(type(client), name, None)

            if callable(value):
                print("\n方法：", name)

                try:
                    print("签名：", inspect.signature(value))
                    print(inspect.getsource(value))
                except (OSError, TypeError, ValueError):
                    pass

        print("\n========== 检查结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())