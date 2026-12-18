# 测试目的：查看 Agent.interrupt_reply 是否存在，以及 ReActConfig 里与中断相关的配置字段。
import inspect

from agentscope.agent import Agent


def main():
    print("========== Agent.interrupt_reply ==========")

    method = getattr(Agent, "interrupt_reply", None)

    if method is None:
        print("方法不存在")
    else:
        print("签名:", inspect.signature(method))
        print(inspect.getsource(method))

    print("\n========== Agent ReactConfig ==========")

    config = Agent.__init__.__annotations__

    for name, value in config.items():
        print(f"{name}: {value}")

    print("\n========== 中断配置字段 ==========")

    from agentscope.agent import ReActConfig

    fields = ReActConfig.model_fields

    for name, field in fields.items():
        if "interrupt" in name:
            print(f"\n字段: {name}")
            print("默认值:", field.default)
            print("描述:", field.description)


if __name__ == "__main__":
    main()