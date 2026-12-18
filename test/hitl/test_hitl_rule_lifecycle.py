# 测试目的：验证 ALLOW 规则只属于添加它的那个 Agent，新建 Agent 不会带上上一份权限上下文。

import asyncio

from agentscope.permission import (
    PermissionRule,
    PermissionBehavior,
)

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit


WALKING_TOOL = "mcp__amap_maps__maps_direction_walking"


async def main():
    print("========== HITL 权限规则生命周期测试 ==========")

    agent1 = None
    agent2 = None

    try:
        # 第一阶段：创建第一个 Agent
        print("\n========== 第一阶段：创建 Agent 1 ==========")

        agent1 = await create_assistant()

        print("Agent 1：", id(agent1))
        print("PermissionEngine 1：", id(agent1._engine))

        # 第二阶段：向 Agent 1 添加规则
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

        # 第三阶段：创建全新的 Agent
        print("\n========== 第三阶段：创建 Agent 2 ==========")

        agent2 = await create_assistant()

        print("Agent 2：", id(agent2))
        print("PermissionEngine 2：", id(agent2._engine))

        # 第四阶段：检查 Agent 2 是否拥有规则
        print("\n========== 第四阶段：检查规则 ==========")

        rules2 = agent2._engine.context.allow_rules.get(
            WALKING_TOOL,
            [],
        )

        print("Agent 1 ALLOW 规则数量：", len(rules1))
        print("Agent 2 ALLOW 规则数量：", len(rules2))

        print(
            "Agent 是否为同一实例：",
            agent1 is agent2,
        )

        print(
            "PermissionEngine 是否为同一实例：",
            agent1._engine is agent2._engine,
        )

        if rules1 and not rules2:
            print("\n结论：新 Agent 没有继承旧 Agent 的 ALLOW 规则。")
        elif rules2:
            print("\n结论：新 Agent 中也存在 ALLOW 规则，需要继续检查来源。")
        else:
            print("\n结论：规则添加或读取异常，请检查测试输出。")

        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
