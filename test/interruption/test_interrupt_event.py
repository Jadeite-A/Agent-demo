# 测试目的：查看 UserInterruptEvent 的构造和源码，确认该事件的字段，并尝试创建实例。

import inspect

from agentscope.event._event import UserInterruptEvent


def main():
    print("========== UserInterruptEvent 类 ==========")

    print("类对象:", UserInterruptEvent)

    print("\n========== 构造函数签名 ==========")
    print(inspect.signature(UserInterruptEvent))

    print("\n========== 类源码 ==========")
    print(inspect.getsource(UserInterruptEvent))

    print("\n========== 初始化测试 ==========")

    try:
        event = UserInterruptEvent()

        print("实例创建成功:", event)
        print("实例类型:", type(event))

        print("\n实例属性:")
        print(vars(event))

    except Exception as exc:
        print("实例创建失败:", repr(exc))


if __name__ == "__main__":
    main()
