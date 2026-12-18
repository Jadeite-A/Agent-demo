# 测试目的：验证本地 Skill 注册进 Toolkit 后能列出说明，并能通过内置查看工具读出 SKILL.md。
import asyncio
import json

from agentscope.skill import LocalSkillLoader
from agentscope.tool import Toolkit, FunctionTool, ToolResponse
from agentscope.message import ToolCallBlock
from agentscope.state import AgentState

from tools.calculator import add, subtract, multiply, divide


async def main():
    # 1. 加载本地 Skill
    loader = LocalSkillLoader(
        directory="skills",
        scan_subdir=True
    )

    # 2. 注册 Skill
    toolkit = Toolkit(
        tools=[
            FunctionTool(add),
            FunctionTool(subtract),
            FunctionTool(multiply),
            FunctionTool(divide)
        ],
        skills_or_loaders=[loader]
    )

    # 获取所有可用 Skill 的说明
    instructions = await toolkit.get_skill_instructions()

    print("\n========== 已加载的 Skill ==========")
    print(instructions)

    # 查看 Toolkit 中注册的全部工具 Schema
    schemas = await toolkit.get_tool_schemas()

    print("\n========== Toolkit 工具列表 ==========")

    for schema in schemas:
        function = schema["function"]

        print(f"\n工具名称：{function['name']}")
        print(f"工具描述：{function['description']}")
        print(f"参数定义：{json.dumps(function['parameters'], ensure_ascii=False, indent=2)}")


    # 3. 构造 Skill 查看工具的调用请求
    tool_call = ToolCallBlock(
        id="call_skill_002",
        name="Skill",
        input=json.dumps({
            "skill": "task-analyzer"
        })
    )

    # 4. 创建 Agent 状态
    state = AgentState()

    # 5. 调用内置 Skill 查看工具
    async for chunk in toolkit.call_tool(tool_call, state):
        if isinstance(chunk, ToolResponse):
            print("Skill 读取状态：", chunk.state)

            if chunk.content:
                print("\n========== SKILL.md 完整内容 ==========")
                print(chunk.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
