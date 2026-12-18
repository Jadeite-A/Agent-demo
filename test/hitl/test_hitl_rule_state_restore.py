# 测试目的：验证 AgentState 经 JSON 往返后，用恢复状态创建的新 Agent 仍持有原来的 ALLOW 规则。
import asyncio

from agentscope.permission import (
    PermissionRule,
    PermissionBehavior,
)
from agentscope.state import AgentState

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit


WALKING_TOOL = "mcp__amap_maps__maps_direction_walking"


async def main():
    print("========== HITL 权限规则状态恢复测试 ==========")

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
        print("是否包含目标工具名称：", WALKING_TOOL in state_json)

        # 第四阶段：反序列化 AgentState
        print("\n========== 第四阶段：反序列化 AgentState ==========")

        restored_state = AgentState.model_validate_json(state_json)

        restored_rules = (
            restored_state.permission_context.allow_rules.get(
                WALKING_TOOL,
                [],
            )
        )

        print("恢复后的 AgentState：", type(restored_state))
        print("恢复后的 ALLOW 规则数量：", len(restored_rules))

        for restored_rule in restored_rules:
            print("恢复的规则：", restored_rule)

        # 第五阶段：使用恢复后的状态创建 Agent 2
        print("\n========== 第五阶段：创建 Agent 2 ==========")

        agent2 = await create_assistant(state=restored_state)

        print("Agent 1：", id(agent1))
        print("Agent 2：", id(agent2))

        print("Agent 是否为同一实例：", agent1 is agent2)

        print(
            "PermissionEngine 是否为同一实例：",
            agent1._engine is agent2._engine,
        )

        # 第六阶段：检查 Agent 2 的权限规则
        print("\n========== 第六阶段：检查恢复后的权限规则 ==========")

        rules2 = agent2._engine.context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("Agent 1 ALLOW 规则数量：", len(rules1))
        print("Agent 2 ALLOW 规则数量：", len(rules2))

        for restored_rule in rules2:
            print("Agent 2 规则：", restored_rule)

        if rules2:
            print("\n结果：新 Agent 已恢复 ALLOW 规则。")
        else:
            print("\n结果：新 Agent 没有恢复 ALLOW 规则。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())