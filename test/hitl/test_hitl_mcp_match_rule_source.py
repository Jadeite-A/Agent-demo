# 测试目的：打印实际 MCPTool.match_rule 的定义类和源码，确认默认参数匹配实现在哪里。

import asyncio
import inspect

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


async def main():
    print("========== MCPTool.match_rule 源码检查 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        await create_assistant()

        client = get_mcp_client()
        tool = await client.get_tool("maps_direction_walking")

        print("工具名称：", tool.name)
        print("工具类型：", type(tool))

        print("\n========== 第二阶段：检查 match_rule ==========")

        method = tool.match_rule

        print("方法所属类：", method.__self__.__class__)
        print("方法签名：", inspect.signature(method))
        print("是否协程函数：", inspect.iscoroutinefunction(method))

        print("\n源码：")
        print(inspect.getsource(method))

        print("\n========== 第三阶段：检查方法定义来源 ==========")

        for cls in type(tool).__mro__:
            if "match_rule" in cls.__dict__:
                print("定义类：", cls)
                print(inspect.getsource(cls.__dict__["match_rule"]))
                break

        print("\n========== 检查结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
