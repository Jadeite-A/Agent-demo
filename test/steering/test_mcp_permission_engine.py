# 测试目的：查看 PermissionEngine 的默认判断顺序和 PermissionDecision 的字段，确认拒绝、询问和允许如何得出。

import inspect

from agents.assistant import create_assistant


async def main():
    agent = await create_assistant()
    engine = agent._engine

    print("========== DEFAULT 权限判断源码 ==========")

    for name in dir(engine):
        if not name.startswith("_check_"):
            continue

        method = getattr(engine, name)

        if not callable(method):
            continue

        print(f"\n方法：{name}")
        print("签名：", inspect.signature(method))

        try:
            print(inspect.getsource(method))
        except (OSError, TypeError) as exc:
            print("源码读取失败：", exc)

    print("\n========== PermissionEngine 类源码 ==========")

    try:
        print(inspect.getsource(type(engine)))
    except (OSError, TypeError) as exc:
        print("源码读取失败：", exc)

    print("\n========== PermissionDecision 定义 ==========")

    from agentscope.permission import PermissionDecision

    print("类型：", PermissionDecision)
    print("模块：", PermissionDecision.__module__)

    try:
        print(inspect.getsource(PermissionDecision))
    except (OSError, TypeError) as exc:
        print("源码读取失败：", exc)

    print("\n========== 检查完成 ==========")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
