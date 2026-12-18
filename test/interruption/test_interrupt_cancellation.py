# 测试目的：查看 Agent._reply_impl 对任务取消的处理，确认运行中的回复可以通过 asyncio 取消来中断。

import inspect

from agentscope.agent import Agent


def inspect_source(cls, method_name):
    method = getattr(cls, method_name, None)

    print(f"\n========== {cls.__name__}.{method_name} ==========")

    if method is None:
        print("不存在")
        return

    print("签名:", inspect.signature(method))

    try:
        source = inspect.getsource(method)
        print(source)

        keywords = [
            "CancelledError",
            "except",
            "finally",
            "asyncio.shield",
            "cancel",
        ]

        print("\n========== 关键字检查 ==========")

        for keyword in keywords:
            count = source.count(keyword)
            print(f"{keyword}: {count}")

    except (OSError, TypeError) as exc:
        print("源码获取失败:", exc)


def main():
    inspect_source(Agent, "_reply_impl")


if __name__ == "__main__":
    main()
