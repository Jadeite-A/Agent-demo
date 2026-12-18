# 测试目的：核对 Agent 当前的 ALLOW、DENY 规则与高德工具在 Toolkit 中的实际注册名称是否一致。

import asyncio

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client


async def main():
    print("========== MCP 工具权限检查 ==========")

    agent = await create_assistant()
    client = get_mcp_client()

    # 检查三个工具的实际名称
    tool_names = [
        "maps_geo",
        "maps_regeocode",
        "maps_around_search",
    ]

    print("\n========== MCP 工具名称 ==========")

    for name in tool_names:
        tool = await client.get_tool(name)
        print(f"请求名称：{name}")
        print(f"实际名称：{tool.name}")

    # 检查 Agent 当前权限规则
    permission_context = agent.state.permission_context

    print("\n========== ALLOW 规则 ==========")

    for tool_name, rules in permission_context.allow_rules.items():
        print(f"\n工具名称：{tool_name}")

        for rule in rules:
            print(f"规则行为：{rule.behavior}")
            print(f"规则来源：{rule.source}")
            print(f"规则内容：{rule.rule_content}")

    print("\n========== DENY 规则 ==========")

    for tool_name, rules in permission_context.deny_rules.items():
        print(f"\n工具名称：{tool_name}")

        for rule in rules:
            print(f"规则行为：{rule.behavior}")
            print(f"规则来源：{rule.source}")

    print("\n========== 检查结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
