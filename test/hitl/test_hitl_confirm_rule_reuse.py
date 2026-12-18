# 测试目的：验证上一轮确认写入的 ALLOW 规则会在下一轮独立请求中生效，同一工具不再要求人工确认。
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
    print("========== HITL ALLOW 规则复用测试 ==========")

    agent = None

    try:
        agent = await create_assistant()

        # 第一轮：触发人工确认
        print("\n========== 第一轮：建立 ALLOW 规则 ==========")

        pending_event = None

        async for event in agent.reply_stream(create_walking_message()):
            if isinstance(event, RequireUserConfirmEvent):
                pending_event = event

                for tool_call in event.tool_calls:
                    print("待确认工具：", tool_call.name)
                    print("工具状态：", tool_call.state)

                break

        if pending_event is None:
            print("第一轮没有触发人工确认，测试无法继续。")
            return

        # 批准当前调用，同时添加 ALLOW 规则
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

        print("\n提交人工确认及 ALLOW 规则")

        async for event in agent.reply_stream(confirm_event):
            if isinstance(event, RequireUserConfirmEvent):
                print("第一轮后续调用再次要求确认：")
                for tool_call in event.tool_calls:
                    print("工具名称：", tool_call.name)

            elif isinstance(event, ToolResultEndEvent):
                print("第一轮工具执行状态：", event.state)

            elif isinstance(event, ReplyEndEvent):
                print("第一轮回复结束：", event.finished_reason)

        # 检查规则
        rules = agent._engine.context.allow_rules.get(WALKING_TOOL, [])

        print("\n当前步行规划工具 ALLOW 规则数量：", len(rules))

        # 第二轮：独立请求，验证规则复用
        print("\n========== 第二轮：独立请求验证 ==========")

        confirm_count = 0
        tool_result_count = 0

        async for event in agent.reply_stream(create_walking_message()):
            if isinstance(event, RequireUserConfirmEvent):
                confirm_count += 1
                print("再次触发人工确认：")

                for tool_call in event.tool_calls:
                    print("待确认工具：", tool_call.name)

            elif isinstance(event, ToolResultEndEvent):
                tool_result_count += 1
                print("工具执行状态：", event.state)

            elif isinstance(event, ReplyEndEvent):
                print("第二轮回复结束：", event.finished_reason)

        print("\n========== 测试结果 ==========")
        print("第二轮人工确认事件数量：", confirm_count)
        print("第二轮工具结果事件数量：", tool_result_count)

        if confirm_count == 0 and tool_result_count > 0:
            print("结果：第二轮没有再次要求人工确认。")
        elif confirm_count > 0:
            print("结果：第二轮仍然触发了人工确认。")
        else:
            print("结果：未观察到工具执行结果，需要检查模型是否调用了目标工具。")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())