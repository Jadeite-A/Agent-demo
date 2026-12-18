# 测试目的：验证 create_toolkit 注册出的工具 Schema 和已加载 Skill 说明。
import asyncio

from tools.toolkit import create_toolkit


async def main():
    # 创建 Toolkit
    toolkit = create_toolkit()

    # 获取工具 Schema
    schemas = await toolkit.get_tool_schemas()

    print("========== 已注册工具 ==========")

    for schema in schemas:
        function = schema["function"]
        print(f"- {function['name']}：{function['description']}")

    # 获取 Skill 说明
    instructions = await toolkit.get_skill_instructions()

    print("\n========== 已加载 Skill ==========")
    print(instructions)


if __name__ == "__main__":
    asyncio.run(main())