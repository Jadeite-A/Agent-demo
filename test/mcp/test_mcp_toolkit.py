# 测试目的：验证把 MCPClient 交给 Toolkit 后能列出工具 Schema，并用取回的工具实例完成一次地图查询。

import asyncio
import json

from agentscope.mcp import MCPClient, HttpMCPConfig
from agentscope.tool import Toolkit

from config.settings import GAODE_API_KEY


async def main():
    # 1. 创建 MCP Client
    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    try:
        # 2. 连接 MCP Server
        await client.connect()
        print("========== MCP Server 连接成功 ==========")

        # 3. 将 MCP Client 交给 Toolkit
        toolkit = Toolkit(mcps=[client])
        print("Toolkit 创建成功！")

        # 4. 获取 Toolkit 中的工具 Schema
        schemas = await toolkit.get_tool_schemas()

        print("\n========== Toolkit 工具列表 ==========")
        for schema in schemas:
            function = schema.get("function", {})
            print("工具名称：", function.get("name"))
            print("工具描述：", function.get("description"))

        # 5. 从 Toolkit 获取指定工具
        tool_name = "mcp__amap_maps__maps_geo"
        tool = await toolkit.get_tool(tool_name)

        if tool is None:
            print(f"\n未找到工具：{tool_name}")
            return

        print(f"\n成功获取工具：{tool.name}")

        # 6. 通过 Toolkit 获取的工具实例执行查询
        print("\n========== 调用高德地图工具 ==========")

        result = await tool(
            address="天安门广场",
            city="北京市",
        )

        print("调用结果：")
        for item in result.content:
            if hasattr(item, "text"):
                print(item.text)
            else:
                print(item)

    finally:
        # 7. 关闭 MCP Client
        await client.close()
        print("\nMCP Client 已关闭")


if __name__ == "__main__":
    asyncio.run(main())
