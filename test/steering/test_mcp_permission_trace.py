# 测试目的：在一次地图工具调用中包装 check_permission，记录实际权限行为、原因和建议规则。

import json

from agentscope.agent import Agent
from agentscope.message import Msg

from agents.assistant import create_assistant


async def main():
    print("========== MCP 权限决策追踪测试 ==========")

    agent = await create_assistant()

    # --------------------------------------------------
    # 1. 包装 PermissionEngine.check_permission
    # --------------------------------------------------
    engine = agent._engine
    original_check_permission = engine.check_permission

    async def traced_check_permission(tool, tool_input):
        print("\n========== 权限检查开始 ==========")
        print("工具名称：", tool.name)
        print(
            "工具参数：",
            json.dumps(tool_input, ensure_ascii=False, indent=2),
        )

        decision = await original_check_permission(
            tool,
            tool_input,
        )

        print("权限行为：", decision.behavior)
        print("决策消息：", decision.message)
        print("决策原因：", decision.decision_reason)
        print("更新后的参数：", decision.updated_input)
        print("是否不可被 ALLOW 覆盖：", decision.bypass_immune)
        print("建议规则：", decision.suggested_rules)
        print("========== 权限检查结束 ==========\n")

        return decision

    engine.check_permission = traced_check_permission

    # --------------------------------------------------
    # 2. 创建测试消息
    # --------------------------------------------------
    message = Msg(
        name="user",
        content=[
            {
                "type": "text",
                "text": "请查询西安市钟楼的经纬度，并介绍它所在的位置。",
            }
        ],
        role="user",
    )

    print("========== 启动 Agent ==========")

    # --------------------------------------------------
    # 3. 监听 Agent 事件
    # --------------------------------------------------
    async for event in agent.reply_stream(
        message,
        yield_final_msg=True,
    ):
        event_name = type(event).__name__

        if event_name in (
            "ToolCallStartEvent",
            "ToolCallEndEvent",
            "ToolResultStartEvent",
            "ToolResultEndEvent",
            "RequireUserConfirmEvent",
            "RequireExternalExecutionEvent",
            "ReplyEndEvent",
        ):
            print(f"\n========== {event_name} ==========")
            print(event)

        elif event_name == "Msg":
            print("\n========== Agent 最终消息 ==========")
            print(event)

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
