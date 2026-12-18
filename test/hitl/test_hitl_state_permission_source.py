# 测试目的：查看 Agent、AgentState 和 PermissionEngine 的对象结构，确认权限规则能进入状态序列化结果。

import asyncio
import inspect
import json

from agentscope.permission import (
    PermissionRule,
    PermissionBehavior,
)

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit


WALKING_TOOL = "mcp__amap_maps__maps_direction_walking"


def print_object_info(title, obj):
    print(f"\n========== {title} ==========")

    if obj is None:
        print("对象不存在")
        return

    print("对象类型：", type(obj))
    print("对象属性：")

    if hasattr(obj, "__dict__"):
        for key, value in vars(obj).items():
            print(f"  {key}: {value}")
    else:
        print("  当前对象没有 __dict__")

    if hasattr(obj, "model_dump"):
        print("\nmodel_dump：")
        print(obj.model_dump())

    if hasattr(obj, "model_dump_json"):
        print("\nmodel_dump_json：")
        print(obj.model_dump_json(indent=2))


async def main():
    print("========== HITL AgentState 权限规则源码检查 ==========")

    try:
        agent = await create_assistant()

        # 添加一条 ALLOW 规则
        rule = PermissionRule(
            tool_name=WALKING_TOOL,
            rule_content=None,
            behavior=PermissionBehavior.ALLOW,
            source="hitl_confirmation",
        )

        agent._engine.add_rule(rule)

        # 检查 Agent 对象结构
        print_object_info("Agent 对象", agent)

        # 检查 AgentState
        state = getattr(agent, "state", None)

        print_object_info("Agent.state", state)

        if state is not None:
            state_class = type(state)

            print("\n========== AgentState 类源码 ==========")

            try:
                print(inspect.getsource(state_class))
            except (OSError, TypeError) as exc:
                print("无法获取源码：", exc)

        # 检查 PermissionEngine
        print_object_info("PermissionEngine", agent._engine)

        # 检查 PermissionEngine Context
        print_object_info(
            "PermissionEngine Context",
            agent._engine.context,
        )

        # 检查序列化结果是否包含权限规则
        print("\n========== 序列化检查 ==========")

        if state is not None and hasattr(state, "model_dump"):
            state_data = state.model_dump()

            serialized = json.dumps(
                state_data,
                ensure_ascii=False,
                default=str,
            )

            print(serialized)

            print(
                "序列化结果是否包含步行规划工具名称：",
                WALKING_TOOL in serialized,
            )
        else:
            print("当前 AgentState 不支持 model_dump，暂不进行此项检查。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
