# 测试目的：查看规则匹配和工具权限输入的源码，确认 rule_content 如何参与一次工具调用的判断。

import asyncio
import inspect

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


async def main():
    print("========== HITL rule_content 源码检查 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        engine = agent._engine

        print("Agent 创建成功")
        print("PermissionEngine 类型：", type(engine))

        print("\n========== 第二阶段：检查规则匹配源码 ==========")

        methods = [
            "_rule_matches",
            "_check_allow_rules",
        ]

        for method_name in methods:
            method = getattr(engine, method_name, None)

            print(f"\n---------- {method_name} ----------")

            if method is None:
                print("未找到该方法")
                continue

            print("方法签名：", inspect.signature(method))
            print(inspect.getsource(method))

        print("\n========== 第三阶段：获取高德步行规划工具 ==========")

        client = get_mcp_client()
        tool = await client.get_tool("maps_direction_walking")

        print("工具名称：", tool.name)
        print("工具类型：", type(tool))

        print("\n========== 第四阶段：检查工具权限输入 ==========")

        method = getattr(tool, "get_permission_inputs", None)

        if method is None:
            print("工具没有 get_permission_inputs 方法")
        else:
            print("方法签名：", inspect.signature(method))
            print(inspect.getsource(method))

        print("\n========== 第五阶段：检查工具输入结构 ==========")

        print("工具输入 Schema：")
        print(getattr(tool, "input_schema", None))

        print("\n========== 源码检查结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
