# 测试目的：验证撤销不限参数的 ALLOW 后，只留下无法匹配的规则时，步行规划会重新要求人工确认。

import asyncio

from agentscope.event import RequireUserConfirmEvent
from agentscope.message import Msg
from agentscope.permission import (
    PermissionRule,
    PermissionBehavior,
)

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
    print("========== HITL 权限规则撤销后执行测试 ==========")

    try:
        # 第一阶段：创建 Agent
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()

        # 第二阶段：添加两条 ALLOW 规则
        print("\n========== 第二阶段：添加 ALLOW 规则 ==========")

        rule1 = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=None,
            behavior=PermissionBehavior.ALLOW,
            source="test_rule_1",
        )

        rule2 = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content="test_pattern",
            behavior=PermissionBehavior.ALLOW,
            source="test_rule_2",
        )

        agent._engine.add_rule(rule1)
        agent._engine.add_rule(rule2)

        print(
            "添加后规则数量：",
            len(
                agent._engine.context.allow_rules.get(
                    WALKING_TOOL,
                    [],
                ),
            ),
        )

        # 第三阶段：撤销宽授权规则
        print("\n========== 第三阶段：撤销宽授权规则 ==========")

        rules = agent._engine.context.allow_rules[WALKING_TOOL]
        rules.remove(rule1)

        print("撤销后规则数量：", len(rules))
        print("保留规则：", rules)

        # 第四阶段：发起独立工具请求
        print("\n========== 第四阶段：发起步行规划请求 ==========")

        confirm_count = 0
        target_tool_seen = False

        async for event in agent.reply_stream(
            create_walking_message(),
        ):
            if isinstance(event, RequireUserConfirmEvent):
                confirm_count += 1

                print("\n捕获人工确认事件：")

                for tool_call in event.tool_calls:
                    print("工具名称：", tool_call.name)

                    if tool_call.name == WALKING_TOOL:
                        target_tool_seen = True

        # 第五阶段：检查结果
        print("\n========== 第五阶段：测试结果 ==========")

        print("人工确认事件数量：", confirm_count)
        print("是否观察到目标工具确认事件：", target_tool_seen)

        if target_tool_seen:
            print("测试通过：撤销 ALLOW 规则后，目标工具重新要求人工确认。")
        elif confirm_count == 0:
            print("测试未通过：没有观察到人工确认事件。")
        else:
            print("测试结果不确定：触发了其他工具的人工确认。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
