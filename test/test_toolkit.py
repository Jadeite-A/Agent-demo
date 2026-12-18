# 测试目的：验证四个本地计算工具注册进 Toolkit 后，能按给定参数执行并返回结果。
# from agentscope.tool import Toolkit

# # 创建一个工具箱
# toolkit = Toolkit()

# print("Toolkit 导入成功！")
# print("Toolkit 类型：", type(toolkit))

# # 查看 Toolkit 当前提供的方法
# print("\nToolkit 可用方法：")

# for name in dir(toolkit):
#     if not name.startswith("_"):
#         print(name)

import asyncio
import json

from agentscope.tool import FunctionTool, Toolkit, ToolResponse
from agentscope.message import ToolCallBlock
from agentscope.state import AgentState

from tools.calculator import add

import asyncio
import json

from agentscope.tool import FunctionTool, Toolkit

from tools.calculator import add, subtract, multiply, divide

import asyncio
import json

from agentscope.tool import FunctionTool, Toolkit, ToolResponse
from agentscope.message import ToolCallBlock
from agentscope.state import AgentState

from tools.calculator import add, subtract, multiply, divide


async def execute_tool(toolkit, tool_name, arguments):
    """统一执行 Toolkit 中的工具。"""

    # 构造工具调用请求
    tool_call = ToolCallBlock(
        id=f"call_{tool_name}",
        name=tool_name,
        input=json.dumps(arguments)
    )

    # 创建 Agent 状态
    state = AgentState()

    # 执行工具并获取最终响应
    async for chunk in toolkit.call_tool(tool_call, state):
        if isinstance(chunk, ToolResponse):
            if chunk.content:
                return chunk.content[0].text

    return None


async def main():
    # 1. 注册四个工具
    toolkit = Toolkit(
        tools=[
            FunctionTool(add),
            FunctionTool(subtract),
            FunctionTool(multiply),
            FunctionTool(divide)
        ]
    )

    # 2. 定义测试任务
    test_cases = [
        ("add", {"a": 10, "b": 5}),
        ("subtract", {"a": 10, "b": 5}),
        ("multiply", {"a": 10, "b": 5}),
        ("divide", {"a": 10, "b": 5})
    ]

    # 3. 统一调用工具
    for tool_name, arguments in test_cases:
        result = await execute_tool(
            toolkit,
            tool_name,
            arguments
        )

        print(f"{tool_name}({arguments}) = {result}")


if __name__ == "__main__":
    asyncio.run(main())
