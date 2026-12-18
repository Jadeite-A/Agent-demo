# 测试目的：检查 AgentScope 2.0.13 是否导出 SteeringMiddleware、SteeringQueue、SteeringReceipt 等类型，并定位对应源码文件。

import importlib
import inspect
from pathlib import Path

import agentscope
import agentscope.middleware


def main():
    print("========== Steering API 检查 ==========")

    print(f"AgentScope 版本: {agentscope.__version__}")

    middleware = agentscope.middleware

    print("\n========== Middleware 模块 ==========")
    print(f"模块路径: {middleware.__file__}")

    print("\n========== 检查公开 API ==========")

    names = [
        "SteeringMiddleware",
        "SteeringQueue",
        "SteeringReceipt",
        "SteeringSource",
        "SteeringInput",
    ]

    for name in names:
        obj = getattr(middleware, name, None)

        if obj is None:
            print(f"{name}: 未从 agentscope.middleware 导出")
            continue

        print(f"\n{name}: {obj}")
        print(f"类型: {type(obj)}")

        if inspect.isclass(obj):
            print(f"构造签名: {inspect.signature(obj)}")

    print("\n========== 搜索 Steering 源码文件 ==========")

    package_dir = Path(middleware.__file__).parent

    files = list(package_dir.rglob("*steer*"))

    if not files:
        print("未找到文件名包含 steer 的源码文件")
    else:
        for file in files:
            print(file)

    print("\n========== 检查完成 ==========")


if __name__ == "__main__":
    main()
