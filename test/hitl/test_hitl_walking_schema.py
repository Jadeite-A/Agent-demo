# 测试目的：打印高德步行规划工具的参数 Schema，确认后续确认流程使用的工具名和入参。
import asyncio
from pprint import pprint

from tools.toolkit import create_toolkit, close_toolkit


async def main():
    print("========== 步行路径规划工具 Schema ==========")

    try:
        toolkit = await create_toolkit()
        schemas = await toolkit.get_tool_schemas()

        target_name = "mcp__amap_maps__maps_direction_walking"

        for schema in schemas:
            function = schema.get("function", {})

            if function.get("name") == target_name:
                pprint(function)
                break
        else:
            print(f"没有找到工具：{target_name}")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())