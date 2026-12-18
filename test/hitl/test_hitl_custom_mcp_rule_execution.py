# 测试目的：验证自定义 MCPTool 按 & 连接的多个参数条件做同时匹配，只有出发地和目的地都命中才允许执行。

import asyncio

from agentscope.message import Msg, TextBlock
from agentscope.event import ConfirmResult, UserConfirmResultEvent
from agentscope.permission import PermissionBehavior, PermissionRule
from agentscope.tool import MCPTool

from agents.assistant import create_assistant
from tools.toolkit import get_mcp_client, close_toolkit


WALKING_TOOL = "mcp__amap_maps__maps_direction_walking"

# 规则一：出发点和目的地必须同时匹配
FULL_ORIGIN = "108.947740,34.259968"
FULL_DESTINATION = "108.964203,34.218530"

# 规则二：只限制出发点
ORIGIN_ONLY = "108.950000,34.250000"

# 其他测试坐标
OTHER_ORIGIN = "108.000000,34.000000"
OTHER_DESTINATION = "108.100000,34.100000"


class CustomMCPTool(MCPTool):
    """支持多个参数条件匹配的自定义 MCPTool。"""

    async def match_rule(self, rule_content, tool_input):
        if rule_content is None:
            return True

        # 使用 & 分隔多个条件，所有条件都满足才匹配
        conditions = rule_content.split("&")

        for condition in conditions:
            key, separator, expected_value = condition.partition("=")

            if not separator:
                return False

            if tool_input.get(key) != expected_value:
                return False

        return True


async def register_custom_tools(agent):
    """注册自定义 MCP 工具。"""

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


async def run_case(agent, origin, destination, description):
    """执行一次权限规则测试。"""

    print(f"\n========== {description} ==========")
    print("出发点：", origin)
    print("目的地：", destination)

    message = Msg(
        name="user",
        role="user",
        content=[
            TextBlock(
                type="text",
                text=(
                    "请使用高德地图步行规划工具规划路线。"
                    f"出发点必须使用：{origin}。"
                    f"目的地必须使用：{destination}。"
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
    print("========== 多参数组合权限规则测试 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()
        print("Agent 创建成功")

        print("\n========== 第二阶段：注册自定义 MCPTool ==========")

        await register_custom_tools(agent)

        print("\n========== 第三阶段：添加 ALLOW 规则 ==========")

        rules = [
            PermissionRule(
                tool_name=WALKING_TOOL,
                rule_content=(
                    f"origin={FULL_ORIGIN}"
                    f"&destination={FULL_DESTINATION}"
                ),
                behavior=PermissionBehavior.ALLOW,
                source="custom_mcp_test",
            ),
            PermissionRule(
                tool_name=WALKING_TOOL,
                rule_content=f"origin={ORIGIN_ONLY}",
                behavior=PermissionBehavior.ALLOW,
                source="custom_mcp_test",
            ),
        ]

        for rule in rules:
            agent._engine.add_rule(rule)
            print("添加规则：", rule.rule_content)

        print("\n========== 第四阶段：组合参数匹配 ==========")

        case1 = await run_case(
            agent,
            FULL_ORIGIN,
            FULL_DESTINATION,
            "场景一：出发点和目的地同时匹配",
        )

        print("\n========== 第五阶段：单参数匹配 ==========")

        case2 = await run_case(
            agent,
            ORIGIN_ONLY,
            OTHER_DESTINATION,
            "场景二：只匹配出发点",
        )

        print("\n========== 第六阶段：参数均不匹配 ==========")

        case3 = await run_case(
            agent,
            OTHER_ORIGIN,
            OTHER_DESTINATION,
            "场景三：没有匹配任何规则",
        )

        print("\n========== 第七阶段：测试结果 ==========")

        passed1 = (
            case1["confirm"] == 0
            and case1["success"] > 0
        )

        passed2 = (
            case2["confirm"] == 0
            and case2["success"] > 0
        )

        passed3 = (
            case3["confirm"] > 0
            and case3["denied"] > 0
        )

        print("组合参数匹配：", passed1)
        print("单参数匹配：", passed2)
        print("全部不匹配：", passed3)

        if passed1 and passed2 and passed3:
            print("\n测试通过：多参数组合权限规则工作正常。")
        else:
            print("\n测试未完全通过，请检查实际工具参数。")

    finally:
        await close_toolkit()

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
