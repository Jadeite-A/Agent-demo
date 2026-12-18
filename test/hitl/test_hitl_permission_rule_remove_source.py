# 测试目的：查看 PermissionEngine 和 PermissionContext 的源码，确认规则按 ALLOW、DENY、ASK 分表存储以及能否删除。

import asyncio
import inspect

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit


async def main():
    print("========== HITL 权限规则撤销 API 源码检查 ==========")

    try:
        agent = await create_assistant()

        engine = agent._engine
        context = engine.context

        engine_type = type(engine)
        context_type = type(context)

        # 第一阶段：检查 PermissionEngine
        print("\n========== 第一阶段：PermissionEngine ==========")

        print("实际类型：", engine_type)
        print("源码文件：", inspect.getfile(engine_type))

        engine_methods = [
            (name, member)
            for name, member in inspect.getmembers(
                engine_type,
                predicate=callable,
            )
            if any(
                keyword in name.lower()
                for keyword in (
                    "rule",
                    "remove",
                    "delete",
                    "clear",
                )
            )
        ]

        print("\n相关方法：")

        for name, method in engine_methods:
            print(f"\n方法名称：{name}")

            try:
                print("方法签名：", inspect.signature(method))
                print(inspect.getsource(method))
            except (OSError, TypeError) as exc:
                print("无法获取源码：", exc)

        # 第二阶段：检查 PermissionContext
        print("\n========== 第二阶段：PermissionContext ==========")

        print("实际类型：", context_type)
        print("源码文件：", inspect.getfile(context_type))

        print("\n字段定义：")

        if hasattr(context_type, "model_fields"):
            for name, field in context_type.model_fields.items():
                print(
                    f"{name}: "
                    f"{field.annotation}"
                )

        context_methods = [
            (name, member)
            for name, member in inspect.getmembers(
                context_type,
                predicate=callable,
            )
            if any(
                keyword in name.lower()
                for keyword in (
                    "rule",
                    "remove",
                    "delete",
                    "clear",
                )
            )
        ]

        print("\n相关方法：")

        for name, method in context_methods:
            print(f"\n方法名称：{name}")

            try:
                print("方法签名：", inspect.signature(method))
                print(inspect.getsource(method))
            except (OSError, TypeError) as exc:
                print("无法获取源码：", exc)

        # 第三阶段：检查当前权限规则存储
        print("\n========== 第三阶段：权限规则存储 ==========")

        print("ALLOW 规则：", context.allow_rules)
        print("DENY 规则：", context.deny_rules)
        print("ASK 规则：", context.ask_rules)

        print("\n========== 检查结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
