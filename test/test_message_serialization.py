# 测试目的：检查 Msg 与 AgentState 的构造和序列化方法，并创建一条消息观察可保存的对象结构。
import inspect

from agentscope.message import Msg
from agentscope.state import AgentState


def print_methods(cls, methods):
    print(f"\n========== {cls.__name__} ==========")

    print("构造函数：")
    print(inspect.signature(cls))

    for method_name in methods:
        method = getattr(cls, method_name, None)

        if callable(method):
            print(f"\n{method_name}：")
            print(inspect.signature(method))
        else:
            print(f"\n{method_name}：不存在")


def main():
    # 检查 Msg 的接口
    print_methods(
        Msg,
        [
            "model_dump",
            "model_validate",
            "model_dump_json",
            "dict",
            "json",
        ],
    )

    # 检查 AgentState 的接口
    print_methods(
        AgentState,
        [
            "model_dump",
            "model_validate",
            "model_dump_json",
            "dict",
            "json",
            "copy",
        ],
    )

    # 创建一条测试消息
    msg = Msg(
        name="user",
        role="user",
        content=[
            {
                "type": "text",
                "text": "这是一条用于测试序列化的消息。",
            }
        ],
    )

    print("\n========== Msg 对象信息 ==========")
    print("对象类型：", type(msg))
    print("对象内容：", msg)


if __name__ == "__main__":
    main()