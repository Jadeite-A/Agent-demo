# 测试目的：验证默认 MCPTool 只在 rule_content 为 None 时匹配成功，空字符串和其他内容都不会按具体参数匹配。

import asyncio

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


async def main():
    print("========== MCPTool rule_content 匹配行为测试 ==========")

    try:
        print("\n========== 第一阶段：获取 MCPTool ==========")

        await create_assistant()

        client = get_mcp_client()
        tool = await client.get_tool("maps_direction_walking")

        print("工具名称：", tool.name)

        tool_input = {
            "origin": "108.947740,34.259968",
            "destination": "108.964203,34.218530",
        }

        print("\n========== 第二阶段：测试 None ==========")

        result_none = await tool.match_rule(None, tool_input)

        print("rule_content=None：", result_none)

        print("\n========== 第三阶段：测试非空字符串 ==========")

        result_pattern = await tool.match_rule(
            "origin=108.947740,34.259968",
            tool_input,
        )

        print("rule_content 为非空字符串：", result_pattern)

        print("\n========== 第四阶段：测试空字符串 ==========")

        result_empty = await tool.match_rule("", tool_input)

        print("rule_content=''：", result_empty)

        print("\n========== 第五阶段：验证结果 ==========")

        if (
            result_none is True
            and result_pattern is False
            and result_empty is False
        ):
            print("测试通过：MCPTool 只支持 None 级别的规则匹配。")
        else:
            print("测试结果不符合预期。")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
