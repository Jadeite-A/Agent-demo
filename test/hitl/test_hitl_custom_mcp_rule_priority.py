# 测试目的：验证自定义参数规则中 DENY 优先于 ASK、ASK 优先于 ALLOW；删掉高优先级规则后下一级生效，参数不匹配则要求确认。

import asyncio

from agentscope.message import Msg, TextBlock
from agentscope.event import ConfirmResult, UserConfirmResultEvent
from agentscope.permission import PermissionBehavior, PermissionRule
from agentscope.tool import MCPTool

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


WALKING_TOOL = "mcp__amap_maps__maps_direction_walking"

ORIGIN = "108.947740,34.259968"
DESTINATION = "108.964203,34.218530"

OTHER_ORIGIN = "108.000000,34.000000"


class CustomMCPTool(MCPTool):
    """支持参数匹配的自定义 MCPTool。"""

    async def match_rule(self, rule_content, tool_input):
        if rule_content is None:
            return True

        for condition in rule_content.split("&"):
            key, separator, expected_value = condition.partition("=")

            if not separator:
                return False

            if tool_input.get(key) != expected_value:
                return False

        return True


async def register_custom_tools(agent):
    """注册自定义 MCPTool，避免重复注册。"""

    client = get_mcp_client()
    toolkit = agent.toolkit

    original_tools = await client.list_tools()

    registered_tools = []

    for tool in original_tools:
        if tool.name == WALKING_TOOL:
            tool = CustomMCPTool(
                mcp_name=client.name,
                tool=tool._tool,
                client_gen=client._get_client_gen,
                timeout=client.execution_timeout,
                stream_progress=client.stream_progress,
                trust_annotations=client.trust_annotations,
            )

        registered_tools.append(tool)

    basic_group = next(
        group for group in toolkit.tool_groups
        if group.name == "basic"
    )

    # 移除原 MCP Client，避免其重新提供同名 MCPTool。
    basic_group.mcps = [
        mcp for mcp in basic_group.mcps
        if mcp is not client
    ]

    # 先移除同名工具，再注册，避免重复覆盖警告。
    for tool in registered_tools:
        await toolkit.remove_tool(tool.name)

    await toolkit.add_tool(registered_tools)

    print("自定义 MCPTool 注册完成")


def add_rule(agent, behavior, content, source):
    rule = PermissionRule(
        tool_name=WALKING_TOOL,
        rule_content=content,
        behavior=behavior,
        source=source,
    )

    agent._engine.add_rule(rule)
    return rule


def remove_rule(agent, rule):
    """从对应权限规则列表中删除指定规则。"""

    context = agent._engine.context

    rule_map = {
        PermissionBehavior.ALLOW: context.allow_rules,
        PermissionBehavior.DENY: context.deny_rules,
        PermissionBehavior.ASK: context.ask_rules,
    }

    rules = rule_map[rule.behavior].get(rule.tool_name, [])

    if rule in rules:
        rules.remove(rule)

    if not rules:
        rule_map[rule.behavior].pop(rule.tool_name, None)


async def run_case(agent, origin, description):
    print(f"\n========== {description} ==========")

    message = Msg(
        name="user",
        role="user",
        content=[
            TextBlock(
                type="text",
                text=(
                    "请使用高德地图步行规划工具规划路线。"
                    f"出发点必须使用：{origin}。"
                    f"目的地必须使用：{DESTINATION}。"
                    "请直接调用工具，不要自行计算路线。"
                ),
            )
        ],
    )

    result = {
        "confirm": 0,
        "success": 0,
        "denied": 0,
    }

    async for event in agent.reply_stream(message):
        event_name = type(event).__name__

        if event_name == "RequireUserConfirmEvent":
            result["confirm"] += 1
            print("触发人工确认事件")

            confirm_event = UserConfirmResultEvent(
                reply_id=event.reply_id,
                confirm_results=[
                    ConfirmResult(
                        confirmed=False,
                        tool_call=tool_call,
                    )
                    for tool_call in event.tool_calls
                ],
            )

            print("自动拒绝本次调用")

            async for resumed_event in agent.reply_stream(confirm_event):
                if type(resumed_event).__name__ == "ToolResultEndEvent":
                    state = str(resumed_event.state)
                    print("工具执行状态：", state)

                    if state == "success":
                        result["success"] += 1
                    elif state == "denied":
                        result["denied"] += 1

        elif event_name == "ToolResultEndEvent":
            state = str(event.state)
            print("工具执行状态：", state)

            if state == "success":
                result["success"] += 1
            elif state == "denied":
                result["denied"] += 1

    print("人工确认次数：", result["confirm"])
    print("成功执行次数：", result["success"])
    print("拒绝执行次数：", result["denied"])

    return result


async def main():
    print("========== 自定义 MCP 参数权限优先级测试 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        await register_custom_tools(agent)

        print("\n========== 第二阶段：添加三种权限规则 ==========")

        allow_rule = add_rule(
            agent,
            PermissionBehavior.ALLOW,
            f"origin={ORIGIN}&destination={DESTINATION}",
            "test_allow",
        )

        ask_rule = add_rule(
            agent,
            PermissionBehavior.ASK,
            f"origin={ORIGIN}&destination={DESTINATION}",
            "test_ask",
        )

        deny_rule = add_rule(
            agent,
            PermissionBehavior.DENY,
            f"origin={ORIGIN}&destination={DESTINATION}",
            "test_deny",
        )

        print("ALLOW、ASK、DENY 规则添加完成")

        print("\n========== 第三阶段：DENY 优先于 ASK 和 ALLOW ==========")

        deny_result = await run_case(
            agent,
            ORIGIN,
            "DENY + ASK + ALLOW",
        )

        deny_passed = (
            deny_result["confirm"] == 0
            and deny_result["denied"] > 0
        )

        print("DENY 优先级验证：", deny_passed)

        print("\n========== 第四阶段：删除 DENY，验证 ASK ==========")

        remove_rule(agent, deny_rule)

        ask_result = await run_case(
            agent,
            ORIGIN,
            "ASK + ALLOW",
        )

        ask_passed = ask_result["confirm"] > 0

        print("ASK 优先级验证：", ask_passed)

        print("\n========== 第五阶段：删除 ASK，验证 ALLOW ==========")

        remove_rule(agent, ask_rule)

        allow_result = await run_case(
            agent,
            ORIGIN,
            "仅保留 ALLOW",
        )

        allow_passed = (
            allow_result["confirm"] == 0
            and allow_result["success"] > 0
        )

        print("ALLOW 自动放行验证：", allow_passed)

        print("\n========== 第六阶段：验证参数不匹配 ==========")

        mismatch_result = await run_case(
            agent,
            OTHER_ORIGIN,
            "参数不匹配",
        )

        mismatch_passed = (
            mismatch_result["confirm"] > 0
            and mismatch_result["denied"] > 0
        )

        print("参数不匹配要求确认：", mismatch_passed)

        print("\n========== 第七阶段：测试结果 ==========")

        results = {
            "DENY 优先于 ASK 和 ALLOW": deny_passed,
            "删除 DENY 后 ASK 生效": ask_passed,
            "删除 ASK 后 ALLOW 生效": allow_passed,
            "参数不匹配要求人工确认": mismatch_passed,
        }

        for name, passed in results.items():
            print(f"{name}：{passed}")

        # 清理剩余规则。
        remove_rule(agent, allow_rule)

        if all(results.values()):
            print("\n测试通过：自定义 MCP 参数权限优先级正常。")
        else:
            print("\n测试未完全通过，请检查实际运行结果。")

    finally:
        await close_toolkit()

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
