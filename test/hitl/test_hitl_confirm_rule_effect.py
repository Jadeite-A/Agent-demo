# 测试目的：验证批准工具调用时附带的 ALLOW 规则会写入权限上下文，并让当前回复继续执行。
import asyncio

from agentscope.event import (
    RequireUserConfirmEvent,
    ConfirmResult,
    UserConfirmResultEvent,
    ToolResultEndEvent,
    ReplyEndEvent,
)
from agentscope.message import Msg
from agentscope.permission import (
    PermissionRule,
    PermissionBehavior,
)

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit


async def main():
    print("========== HITL 人工确认与权限规则测试 ==========")

    agent = None

    try:
        agent = await create_assistant()

        message = Msg(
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

        print("\n========== 第一阶段：等待人工确认 ==========")

        pending_event = None

        async for event in agent.reply_stream(message):
            print("事件类型：", type(event).__name__)

            if isinstance(event, RequireUserConfirmEvent):
                pending_event = event

                for tool_call in event.tool_calls:
                    print("待确认工具：", tool_call.name)
                    print("工具参数：", tool_call.input)
                    print("工具状态：", tool_call.state)

                break

        if pending_event is None:
            print("没有捕获到人工确认事件")
            return

        print("\n========== 第二阶段：批准并添加 ALLOW 规则 ==========")

        results = []

        for tool_call in pending_event.tool_calls:
            rule = PermissionRule(
                tool_name=tool_call.name,
                rule_content=None,
                behavior=PermissionBehavior.ALLOW,
                source="hitl_confirmation",
            )

            results.append(
                ConfirmResult(
                    confirmed=True,
                    tool_call=tool_call,
                    rules=[rule],
                ),
            )

        confirm_event = UserConfirmResultEvent(
            reply_id=pending_event.reply_id,
            confirm_results=results,
        )

        print("人工确认：允许")
        print("附加 ALLOW 规则：已构造")

        print("\n========== 第三阶段：恢复 Agent 执行 ==========")

        async for event in agent.reply_stream(confirm_event):
            print("事件类型：", type(event).__name__)

            if isinstance(event, ToolResultEndEvent):
                print("工具执行状态：", event.state)

            if isinstance(event, RequireUserConfirmEvent):
                print("\n再次触发人工确认：")
                for tool_call in event.tool_calls:
                    print("工具名称：", tool_call.name)
                    print("工具参数：", tool_call.input)

            if isinstance(event, ReplyEndEvent):
                print("回复结束状态：", event.finished_reason)

        print("\n========== 第四阶段：检查权限规则 ==========")

        for tool_call in pending_event.tool_calls:
            rules = agent._engine.context.allow_rules.get(
                tool_call.name,
                [],
            )

            print("工具名称：", tool_call.name)
            print("ALLOW 规则数量：", len(rules))

            for rule in rules:
                print("规则内容：", rule)

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())