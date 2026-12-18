# 测试目的：验证继承 MCPTool 并重写 match_rule 后，自定义工具能替换进 Toolkit，并被 Agent 的权限检查取到。

import asyncio

from agentscope.tool import MCPTool

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


WALKING_TOOL = "mcp__amap_maps__maps_direction_walking"


class CustomMCPTool(MCPTool):
    """支持参数匹配的自定义 MCPTool。"""

    async def match_rule(self, rule_content, tool_input):
        if rule_content is None:
            return True

        # 本次先使用简单的 key=value 匹配格式
        if "=" not in rule_content:
            return False

        key, expected_value = rule_content.split("=", 1)

        return tool_input.get(key) == expected_value


async def main():
    print("========== 自定义 MCPTool 注册测试 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        client = get_mcp_client()
        toolkit = agent.toolkit

        print("Agent 创建成功")

        print("\n========== 第二阶段：获取原始 MCP 工具 ==========")

        original_tools = await client.list_tools()

        print("获取工具数量：", len(original_tools))

        custom_tool = None
        registered_tools = []

        for tool in original_tools:
            if tool.name == WALKING_TOOL:
                custom_tool = CustomMCPTool(
                    mcp_name=client.name,
                    tool=tool._tool,
                    client_gen=client._get_client_gen,
                    timeout=client.execution_timeout,
                    stream_progress=client.stream_progress,
                    trust_annotations=client.trust_annotations,
                )

                registered_tools.append(custom_tool)
            else:
                registered_tools.append(tool)

        if custom_tool is None:
            raise RuntimeError("没有找到目标步行规划工具")

        print("原始工具数量：", len(original_tools))
        print("替换后工具数量：", len(registered_tools))
        print("自定义工具类型：", type(custom_tool))

        print("\n========== 第三阶段：替换 Toolkit 中的 MCP 注册 ==========")

        basic_group = next(
            group
            for group in toolkit.tool_groups
            if group.name == "basic"
        )

        basic_group.mcps = [
            mcp for mcp in basic_group.mcps
            if mcp is not client
        ]

        await toolkit.add_tool(registered_tools)

        print("剩余 MCP Client 数量：", len(basic_group.mcps))
        print("注册工具数量：", len(basic_group.tools))

        print("\n========== 第四阶段：检查工具实例 ==========")

        registered_tool = await toolkit.get_tool(WALKING_TOOL)

        print("获取工具类型：", type(registered_tool))
        print("是否为自定义实例：", registered_tool is custom_tool)

        print("\n========== 第五阶段：检查自定义匹配逻辑 ==========")

        tool_input = {
            "origin": "108.947740,34.259968",
            "destination": "108.964203,34.218530",
        }

        matched = await registered_tool.match_rule(
            "origin=108.947740,34.259968",
            tool_input,
        )

        unmatched = await registered_tool.match_rule(
            "origin=108.000000,34.000000",
            tool_input,
        )

        print("匹配结果：", matched)
        print("不匹配结果：", unmatched)

        print("\n========== 第六阶段：检查 Agent 权限检查使用的工具 ==========")

        available_tool = await toolkit.check_tool_available(
            WALKING_TOOL,
            agent.state.tool_context.activated_groups,
        )

        print("权限检查工具类型：", type(available_tool))
        print("是否为自定义实例：", available_tool is custom_tool)

        if (
            registered_tool is custom_tool
            and matched is True
            and unmatched is False
            and available_tool is custom_tool
        ):
            print("\n测试通过：自定义 MCPTool 已注册并被 Agent 获取。")
        else:
            print("\n测试未通过：请检查工具注册结果。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())

