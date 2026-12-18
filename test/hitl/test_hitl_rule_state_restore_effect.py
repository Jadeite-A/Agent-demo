# 测试目的：验证从恢复状态创建的新 Agent 执行步行规划时，会按已恢复的 ALLOW 规则直接放行。

import asyncio

from agentscope.event import (
    RequireUserConfirmEvent,
    ToolResultEndEvent,
    ReplyEndEvent,
)
from agentscope.message import Msg
from agentscope.permission import (
    PermissionRule,
    PermissionBehavior,
)
from agentscope.state import AgentState

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit


WALKING_TOOL = "mcp__amap_maps__maps_direction_walking"


def create_walking_message():
    return Msg(
        name="user",
        role="user",
        content=[
            {
                "type": "text",
                "text": (
                    "请使用高德地图步行路径规划工具，"
                    "查询从西安钟楼（108.947740,34.259968）"
                    "到大雁塔（108.964203,34.218530）的路线。"
                    "必须调用 maps_direction_walking 工具。"
                ),
            },
        ],
    )


async def main():
    print("========== HITL 权限规则恢复后执行测试 ==========")

    try:
        # 第一阶段：创建 Agent 1
        print("\n========== 第一阶段：创建 Agent 1 ==========")

        agent1 = await create_assistant()

        # 第二阶段：添加 ALLOW 规则
        print("\n========== 第二阶段：添加 ALLOW 规则 ==========")

        rule = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=None,
            behavior=PermissionBehavior.ALLOW,
            source="hitl_confirmation",
        )

        agent1._engine.add_rule(rule)

        rules1 = agent1._engine.context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("Agent 1 ALLOW 规则数量：", len(rules1))

        # 第三阶段：序列化 AgentState
        print("\n========== 第三阶段：序列化 AgentState ==========")

        state_json = agent1.state.model_dump_json()

        print("序列化成功")
        print("JSON 长度：", len(state_json))

        # 第四阶段：反序列化 AgentState
        print("\n========== 第四阶段：恢复 AgentState ==========")

        restored_state = AgentState.model_validate_json(state_json)

        restored_rules = (
            restored_state.permission_context.allow_rules.get(
                WALKING_TOOL,
                [],
            )
        )

        print("恢复后的 ALLOW 规则数量：", len(restored_rules))

        # 第五阶段：创建 Agent 2
        print("\n========== 第五阶段：创建 Agent 2 ==========")

        agent2 = await create_assistant(state=restored_state)

        print("Agent 1：", id(agent1))
        print("Agent 2：", id(agent2))
        print("是否为同一实例：", agent1 is agent2)

        rules2 = agent2._engine.context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("Agent 2 ALLOW 规则数量：", len(rules2))

        # 第六阶段：使用 Agent 2 执行独立请求
        print("\n========== 第六阶段：执行独立请求 ==========")

        confirm_count = 0
        tool_result_count = 0
        success_count = 0
        denied_count = 0
        target_tool_seen = False

        async for event in agent2.reply_stream(
            create_walking_message(),
        ):
            event_name = type(event).__name__

            if isinstance(event, RequireUserConfirmEvent):
                confirm_count += 1

                print("\n触发人工确认：")

                for tool_call in event.tool_calls:
                    print("工具名称：", tool_call.name)

                    if tool_call.name == WALKING_TOOL:
                        target_tool_seen = True

            elif isinstance(event, ToolResultEndEvent):
                tool_result_count += 1

                print("工具执行状态：", event.state)

                if event.state == "success":
                    success_count += 1
                elif event.state == "denied":
                    denied_count += 1

            elif isinstance(event, ReplyEndEvent):
                print("回复结束状态：", event.finished_reason)

        # 第七阶段：输出结果
        print("\n========== 第七阶段：测试结果 ==========")

        print("人工确认事件数量：", confirm_count)
        print("工具结果事件数量：", tool_result_count)
        print("成功执行数量：", success_count)
        print("拒绝执行数量：", denied_count)
        print("是否观察到目标工具的确认事件：", target_tool_seen)

        if confirm_count == 0 and success_count > 0:
            print("\n测试通过：恢复后的 ALLOW 规则生效。")
        elif target_tool_seen:
            print("\n测试未通过：目标工具仍然要求人工确认。")
        else:
            print("\n测试结果不确定：请检查模型是否调用了目标工具。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
