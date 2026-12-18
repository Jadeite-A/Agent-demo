# 测试目的：打印指定高德 MCP 工具的 JSON Schema，确认 Agent 调用时需要传入的参数。

import asyncio
import json

from tools.toolkit import create_toolkit


async def main():
    print("========== MCP 工具 Schema 检查 ==========")

    toolkit = await create_toolkit()

    schemas = await toolkit.get_tool_schemas()

    target_names = {
        "mcp__amap_maps__maps_geo",
        "mcp__amap_maps__maps_search_detail",
    }

    for schema in schemas:
        function = schema.get("function", {})
        name = function.get("name")

        if name in target_names:
            print(f"\n========== {name} ==========")
            print(
                json.dumps(
                    schema,
                    ensure_ascii=False,
                    indent=4,
                )
            )

    print("\n========== 检查结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
