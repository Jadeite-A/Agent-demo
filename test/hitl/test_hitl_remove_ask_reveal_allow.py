# 测试目的：验证删掉 DENY 和 ASK 之后，剩余的 ALLOW 会直接放行步行规划工具。

import asyncio

from agentscope.event import (
    RequireUserConfirmEvent,
    ToolCallStartEvent,
    ToolResultEndEvent,
)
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
    print("========== HITL 删除 ASK 后 ALLOW 生效测试 ==========")

    try:
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()

        print("\n========== 第二阶段：添加三种权限规则 ==========")

        allow_rule = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=None,
            behavior=PermissionBehavior.ALLOW,
            source="test_allow",
        )

        ask_rule = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=None,
            behavior=PermissionBehavior.ASK,
            source="test_ask",
        )

        deny_rule = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=None,
            behavior=PermissionBehavior.DENY,
            source="test_deny",
        )

        for rule in (allow_rule, ask_rule, deny_rule):
            agent._engine.add_rule(rule)

        context = agent._engine.context

        print("ALLOW 规则数量：", len(context.allow_rules.get(WALKING_TOOL, [])))
        print("ASK 规则数量：", len(context.ask_rules.get(WALKING_TOOL, [])))
        print("DENY 规则数量：", len(context.deny_rules.get(WALKING_TOOL, [])))

        print("\n========== 第三阶段：依次删除 DENY 和 ASK ==========")

        context.deny_rules[WALKING_TOOL].remove(deny_rule)
        if not context.deny_rules[WALKING_TOOL]:
            context.deny_rules.pop(WALKING_TOOL)

        context.ask_rules[WALKING_TOOL].remove(ask_rule)
        if not context.ask_rules[WALKING_TOOL]:
            context.ask_rules.pop(WALKING_TOOL)

        print("剩余 DENY：", context.deny_rules)
        print("剩余 ASK：", context.ask_rules)
        print("剩余 ALLOW：", context.allow_rules.get(WALKING_TOOL, []))

        print("\n========== 第四阶段：发起步行规划请求 ==========")

        target_tool_seen = False
        confirm_count = 0
        success_count = 0
        denied_count = 0

        async for event in agent.reply_stream(create_walking_message()):

            if isinstance(event, ToolCallStartEvent):
                print("工具调用：", event.tool_call_name)

                if event.tool_call_name == WALKING_TOOL:
                    target_tool_seen = True

            elif isinstance(event, RequireUserConfirmEvent):
                confirm_count += 1

                for tool_call in event.tool_calls:
                    print("人工确认工具：", tool_call.name)

            elif isinstance(event, ToolResultEndEvent):
                print("工具结果状态：", event.state)

                if event.state == "success":
                    success_count += 1
                elif event.state == "denied":
                    denied_count += 1

        print("\n========== 第五阶段：测试结果 ==========")

        print("是否调用目标工具：", target_tool_seen)
        print("人工确认事件数量：", confirm_count)
        print("成功执行数量：", success_count)
        print("拒绝执行数量：", denied_count)

        if (
            target_tool_seen
            and confirm_count == 0
            and success_count > 0
            and denied_count == 0
        ):
            print("\n测试通过：删除 DENY 和 ASK 后，ALLOW 规则生效。")
        else:
            print("\n测试结果不符合预期，请检查事件输出。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
