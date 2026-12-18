# 测试目的：打印 maps_geo 的 is_mcp、is_external_tool、is_state_injected，确认这个 MCP 工具自身携带的执行标记。

import asyncio

from agentscope.mcp import MCPClient, HttpMCPConfig
from config.settings import GAODE_API_KEY


async def main():
    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    try:
        await client.connect()
        print("高德 MCP 连接成功！")

        tool = await client.get_tool("maps_geo")

        print("\n========== MCP 工具信息 ==========")
        print("工具类型：", type(tool))
        print("工具名称：", tool.name)

        print("\n========== 关键属性 ==========")

        for attr in [
            "is_mcp",
            "is_external_tool",
            "is_state_injected",
        ]:
            print(f"{attr}: {getattr(tool, attr, '属性不存在')}")

    finally:
        await client.close()
        print("\nMCP Client 已关闭！")


if __name__ == "__main__":
    asyncio.run(main())
