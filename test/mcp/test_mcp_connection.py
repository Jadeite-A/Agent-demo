# 测试目的：验证无状态 MCPClient 能通过 HttpMCPConfig 连上高德地图服务，并用 list_tools 发现远端工具。
import asyncio

from agentscope.mcp import MCPClient, HttpMCPConfig

from config.settings import GAODE_API_KEY


async def main():
    if not GAODE_API_KEY:
        print("错误：未读取到 GAODE_API_KEY，请检查 .env 和 config/settings.py")
        return

    # 创建高德地图 MCP Client
    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    print("========== MCP 连接测试 ==========")
    print("MCP Server：高德地图")
    print("通信方式：Streamable HTTP")
    print("客户端类型：MCPClient")
    print("连接模式：Stateless")

    try:
        # 获取 MCP Server 提供的工具列表
        tools = await client.list_tools()

        print("\n========== 工具发现成功 ==========")
        print(f"发现工具数量：{len(tools)}")

        for index, tool in enumerate(tools, start=1):
            print(f"\n{index}. {tool.name}")
            print(f"   描述：{tool.description}")

    except Exception as e:
        error_message = str(e).replace(GAODE_API_KEY, "***")

        print("\nMCP 连接或工具发现失败！")
        print(f"异常类型：{type(e).__name__}")
        print(f"异常信息：{error_message}")


if __name__ == "__main__":
    asyncio.run(main())