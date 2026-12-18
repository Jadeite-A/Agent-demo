# 测试目的：验证从列表中移除指定 ALLOW 规则后，权限引擎与 AgentState 保持一致，序列化恢复时只留下剩余规则。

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
    print("========== HITL 权限规则撤销效果测试 ==========")

    try:
        # 第一阶段：创建 Agent
        print("\n========== 第一阶段：创建 Agent ==========")

        agent = await create_assistant()

        engine_context = agent._engine.context
        state_context = agent.state.permission_context

        print(
            "Engine Context 与 AgentState Context 是否为同一实例：",
            engine_context is state_context,
        )

        # 第二阶段：添加两条测试规则
        print("\n========== 第二阶段：添加测试规则 ==========")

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

        rules = engine_context.allow_rules.get(WALKING_TOOL, [])

        print("添加后规则数量：", len(rules))

        for rule in rules:
            print("规则：", rule)

        # 第三阶段：撤销指定规则
        print("\n========== 第三阶段：撤销指定规则 ==========")

        rules.remove(rule1)

        # 如果该工具已经没有规则，则清理对应键
        if not rules:
            engine_context.allow_rules.pop(WALKING_TOOL, None)

        remaining_rules = engine_context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("撤销后规则数量：", len(remaining_rules))

        for rule in remaining_rules:
            print("保留规则：", rule)

        # 第四阶段：检查 AgentState 是否同步
        print("\n========== 第四阶段：检查 AgentState ==========")

        state_rules = state_context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("AgentState 中规则数量：", len(state_rules))

        for rule in state_rules:
            print("AgentState 规则：", rule)

        # 第五阶段：序列化并恢复
        print("\n========== 第五阶段：序列化与恢复 ==========")

        state_json = agent.state.model_dump_json()

        restored_state = AgentState.model_validate_json(state_json)

        restored_rules = (
            restored_state.permission_context.allow_rules.get(
                WALKING_TOOL,
                [],
            )
        )

        print("序列化成功")
        print("恢复后的规则数量：", len(restored_rules))

        for rule in restored_rules:
            print("恢复规则：", rule)

        # 第六阶段：测试结果
        print("\n========== 第六阶段：测试结果 ==========")

        if (
            len(remaining_rules) == 1
            and remaining_rules[0] == rule2
            and len(state_rules) == 1
            and state_rules[0] == rule2
            and len(restored_rules) == 1
            and restored_rules[0] == rule2
        ):
            print("测试通过：指定规则已撤销，其他规则得到保留。")
            print("测试通过：撤销结果同步到 AgentState 并可序列化恢复。")
        else:
            print("测试未通过：请检查规则存储与状态同步情况。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
