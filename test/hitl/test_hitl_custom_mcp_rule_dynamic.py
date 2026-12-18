# 测试目的：验证参数级 ALLOW 可以在运行中添加并删除：命中时直接执行，删除后相同参数重新要求人工确认。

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


class CustomMCPTool(MCPTool):
    """支持参数匹配的自定义 MCPTool。"""

    async def match_rule(self, rule_content, tool_input):
        if rule_content is None:
            return True

        conditions = rule_content.split("&")

        for condition in conditions:
            key, separator, expected_value = condition.partition("=")

            if not separator:
                return False

            if tool_input.get(key) != expected_value:
                return False

        return True


async def register_custom_tools(agent):
    """注册自定义 MCPTool。"""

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

    basic_group.mcps = [
        mcp for mcp in basic_group.mcps
        if mcp is not client
    ]

    await toolkit.add_tool(registered_tools)

    print("自定义 MCPTool 注册完成")


async def run_case(agent, description):
    """使用相同参数执行一次步行规划请求。"""

    print(f"\n========== {description} ==========")

    message = Msg(
        name="user",
        role="user",
        content=[
            TextBlock(
                type="text",
                text=(
                    "请使用高德地图步行规划工具规划路线。"
                    f"出发点必须使用：{ORIGIN}。"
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

            for tool_call in event.tool_calls:
                print("待确认工具：", tool_call.name)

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
    print("========== HITL 动态权限规则测试 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        print("Agent 创建成功")

        print("\n========== 第二阶段：注册自定义 MCPTool ==========")

        await register_custom_tools(agent)

        print("\n========== 第三阶段：动态添加 ALLOW 规则 ==========")

        rule = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=(
                f"origin={ORIGIN}&destination={DESTINATION}"
            ),
            behavior=PermissionBehavior.ALLOW,
            source="dynamic_permission_test",
        )

        agent._engine.add_rule(rule)

        rules = agent._engine.context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("添加后 ALLOW 规则数量：", len(rules))

        print("\n========== 第四阶段：验证规则生效 ==========")

        before_remove = await run_case(
            agent,
            "删除规则前：匹配参数自动执行",
        )

        print("\n========== 第五阶段：动态删除 ALLOW 规则 ==========")

        rules = agent._engine.context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        if rule in rules:
            rules.remove(rule)

        if not rules:
            agent._engine.context.allow_rules.pop(
                WALKING_TOOL,
                None,
            )

        remaining_rules = agent._engine.context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("删除后 ALLOW 规则数量：", len(remaining_rules))

        print("\n========== 第六阶段：验证规则撤销效果 ==========")

        after_remove = await run_case(
            agent,
            "删除规则后：相同参数重新要求人工确认",
        )

        print("\n========== 第七阶段：测试结果 ==========")

        add_passed = (
            before_remove["confirm"] == 0
            and before_remove["success"] > 0
        )

        remove_passed = len(remaining_rules) == 0

        effect_passed = (
            after_remove["confirm"] > 0
            and after_remove["denied"] > 0
        )

        print("添加规则后自动执行：", add_passed)
        print("规则成功删除：", remove_passed)
        print("删除后重新要求确认：", effect_passed)

        if add_passed and remove_passed and effect_passed:
            print("\n测试通过：动态添加和撤销权限规则正常。")
        else:
            print("\n测试未完全通过，请检查实际运行结果。")

    finally:
        await close_toolkit()

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
