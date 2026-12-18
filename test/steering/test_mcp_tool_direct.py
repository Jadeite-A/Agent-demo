# 测试目的：绕过模型推理，直接通过 Toolkit 执行一个高德 MCP 工具，确认工具本身可以返回结果。

import asyncio
import json
import uuid

from agents.assistant import create_assistant
from agentscope.message._block import ToolCallBlock


async def main():
    print("========== MCP 工具直接调用测试 ==========")

    agent = await create_assistant()
    toolkit = agent.toolkit

    tool_name = "mcp__amap_maps__maps_around_search"

    # 获取 MCP 工具对象
    tool = await toolkit.get_tool(tool_name)

    if tool is None:
        print(f"工具不存在：{tool_name}")
        return

    print(f"工具名称：{tool.name}")
    print(f"是否 MCP 工具：{tool.is_mcp}")

    # 构造工具调用参数
    arguments = {
        "keywords": "钟楼",
        "location": "108.947740,34.259968",
        "radius": "500",
    }

    tool_call = ToolCallBlock(
        id=uuid.uuid4().hex,
        name=tool_name,
        input=json.dumps(arguments, ensure_ascii=False),
    )

    print("\n========== 工具调用参数 ==========")
    print(json.dumps(arguments, ensure_ascii=False, indent=4))

    print("\n========== 开始执行 MCP 工具 ==========")

    try:
        async for result in toolkit.call_tool(
            tool_call=tool_call,
            state=agent.state,
        ):
            print("\n返回对象类型：", type(result).__name__)
            print("返回状态：", getattr(result, "state", None))

            content = getattr(result, "content", None)
            if content is not None:
                for block in content:
                    if getattr(block, "type", None) == "text":
                        print("返回文本：")
                        print(block.text)
                    else:
                        print("返回内容块：", block)

    except Exception as e:
        print("\n工具调用异常：")
        print(type(e).__name__, str(e))

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
