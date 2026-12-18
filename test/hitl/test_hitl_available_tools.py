# 测试目的：列出当前 Toolkit 已注册工具的名称和描述，确认人机交互实验可以使用哪些工具。
import asyncio

from tools.toolkit import create_toolkit, close_toolkit


async def main():
    print("========== HITL 可用工具检查 ==========")

    try:
        toolkit = await create_toolkit()
        schemas = await toolkit.get_tool_schemas()

        print(f"\n工具总数：{len(schemas)}")
        print("\n========== 已注册工具 ==========")

        for schema in schemas:
            function = schema.get("function", {})

            name = function.get("name", "")
            description = function.get("description", "")

            print(f"\n工具名称：{name}")
            print(f"工具描述：{description}")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())