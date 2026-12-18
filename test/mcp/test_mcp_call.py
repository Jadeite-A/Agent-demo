# 测试目的：验证从 MCPClient 取得 maps_geo 后，能直接查询天安门广场的地理编码结果。
import asyncio

from agentscope.mcp import MCPClient, HttpMCPConfig

from config.settings import GAODE_API_KEY


async def main():
    if not GAODE_API_KEY:
        print("错误：未读取到 GAODE_API_KEY")
        return

    # 创建高德地图 MCP Client
    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    print("========== MCP 工具调用测试 ==========")

    try:
        # 第一步：获取 maps_geo 工具
        tool = await client.get_tool("maps_geo")

        print("工具获取成功！")
        print(f"工具名称：{tool.name}")

        # 第二步：调用工具
        result = await tool(
            address="天安门广场",
            city="北京市",
        )

        print("\n========== 工具调用成功 ==========")
        print("查询地址：天安门广场")
        print("查询城市：北京市")

        print("\n========== 返回结果 ==========")
        print(result)

    except Exception as e:
        error_message = str(e).replace(GAODE_API_KEY, "***")

        print("\nMCP 工具调用失败！")
        print(f"异常类型：{type(e).__name__}")
        print(f"异常信息：{error_message}")


if __name__ == "__main__":
    asyncio.run(main())