# 测试目的：验证带出发地和目的地条件的 ALLOW 能随 AgentState 保存并恢复，新 Agent 仍按这些参数决定是否放行。

import asyncio

from agentscope.state import AgentState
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


async def run_case(agent, origin, description):
    """执行一次权限测试。"""

    print(f"\n========== {description} ==========")
    print("请求出发坐标：", origin)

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
    print("========== 自定义 MCP 权限规则恢复测试 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent 1 ==========")

        agent1 = await create_assistant()
        print("Agent 1 创建成功")

        print("\n========== 第二阶段：注册自定义 MCPTool ==========")

        await register_custom_tools(agent1)

        print("\n========== 第三阶段：添加参数级 ALLOW 规则 ==========")

        rule = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=(
                f"origin={ORIGIN}&destination={DESTINATION}"
            ),
            behavior=PermissionBehavior.ALLOW,
            source="custom_mcp_restore_test",
        )

        agent1._engine.add_rule(rule)

        rules = agent1.state.permission_context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("Agent 1 ALLOW 规则数量：", len(rules))
        print("规则内容：", rule.rule_content)

        print("\n========== 第四阶段：序列化 AgentState ==========")

        state_json = agent1.state.model_dump_json()

        print("序列化成功")
        print("JSON 长度：", len(state_json))
        print(
            "是否包含目标工具名称：",
            WALKING_TOOL in state_json,
        )

        print("\n========== 第五阶段：恢复 AgentState ==========")

        restored_state = AgentState.model_validate_json(state_json)

        restored_rules = (
            restored_state.permission_context.allow_rules.get(
                WALKING_TOOL,
                [],
            )
        )

        print("恢复后的 AgentState：", type(restored_state))
        print("恢复后的 ALLOW 规则数量：", len(restored_rules))

        print("\n========== 第六阶段：创建 Agent 2 ==========")

        agent2 = await create_assistant(state=restored_state)

        print("Agent 2 创建成功")
        print(
            "Agent 是否为同一实例：",
            agent1 is agent2,
        )

        await register_custom_tools(agent2)

        restored_rules = agent2.state.permission_context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("Agent 2 ALLOW 规则数量：", len(restored_rules))

        print("\n========== 第七阶段：验证恢复后的参数匹配 ==========")

        match_result = await run_case(
            agent2,
            ORIGIN,
            "恢复后的规则匹配测试",
        )

        print("\n========== 第八阶段：验证恢复后的参数不匹配 ==========")

        mismatch_result = await run_case(
            agent2,
            OTHER_ORIGIN,
            "恢复后的规则不匹配测试",
        )

        print("\n========== 第九阶段：测试结果 ==========")

        restore_passed = len(restored_rules) == 1

        match_passed = (
            match_result["confirm"] == 0
            and match_result["success"] > 0
        )

        mismatch_passed = (
            mismatch_result["confirm"] > 0
            and mismatch_result["denied"] > 0
        )

        print("权限规则恢复成功：", restore_passed)
        print("匹配参数自动执行：", match_passed)
        print("不匹配参数要求确认：", mismatch_passed)

        if restore_passed and match_passed and mismatch_passed:
            print("\n测试通过：自定义参数权限规则可以序列化恢复并生效。")
        else:
            print("\n测试未完全通过，请检查实际运行结果。")

    finally:
        await close_toolkit()

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
