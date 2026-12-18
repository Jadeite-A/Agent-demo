# 测试目的：验证默认权限下工具需要确认；只给 maps_geo 写入 ALLOW 后该工具放行，其他工具保持原来的决定。

from agentscope.mcp import MCPClient, HttpMCPConfig
from agentscope.permission import (
    PermissionBehavior,
    PermissionContext,
    PermissionEngine,
    PermissionRule,
)
from config.settings import GAODE_API_KEY


async def main():
    # 1. 创建并连接高德 MCP Client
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

        # 2. 获取两个 MCP 工具
        geo_tool = await client.get_tool("maps_geo")
        tools = await client.list_tools()

        other_tool = next(
            tool for tool in tools
            if tool.name != geo_tool.name
        )

        print("\n========== 测试工具 ==========")
        print("授权目标:", geo_tool.name)
        print("未授权工具:", other_tool.name)

        # 3. 准备测试参数
        geo_input = {
            "address": "天安门广场",
            "city": "北京市",
        }

        other_input = {}

        # 4. 测试默认权限
        default_context = PermissionContext()
        default_engine = PermissionEngine(default_context)

        default_result = await default_engine.check_permission(
            geo_tool,
            geo_input,
        )

        print("\n========== 默认权限 ==========")
        print("maps_geo:", default_result.behavior)

        # 5. 配置只允许 maps_geo
        permission_context = PermissionContext(
            allow_rules={
                geo_tool.name: [
                    PermissionRule(
                        tool_name=geo_tool.name,
                        rule_content=None,
                        behavior=PermissionBehavior.ALLOW,
                        source="userSettings",
                    )
                ]
            }
        )

        permission_engine = PermissionEngine(permission_context)

        # 6. 测试授权后的 maps_geo
        geo_result = await permission_engine.check_permission(
            geo_tool,
            geo_input,
        )

        print("\n========== 授权后的权限 ==========")
        print("maps_geo:", geo_result.behavior)
        print("原因:", geo_result.message)

        # 7. 测试其他 MCP 工具
        other_result = await permission_engine.check_permission(
            other_tool,
            other_input,
        )

        print("\n========== 其他工具权限 ==========")
        print(other_tool.name, ":", other_result.behavior)

    finally:
        await client.close()
        print("\nMCP Client 已关闭！")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
