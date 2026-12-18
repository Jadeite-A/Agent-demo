# 测试目的：查看模型调用开始、模型调用结束和文本增量事件的字段，确定回复过程中可以提交补充输入的时机。

import inspect

from agentscope.event._event import (
    ModelCallStartEvent,
    ModelCallEndEvent,
    TextBlockDeltaEvent,
)


def inspect_event(event_class):
    print(f"\n========== {event_class.__name__} ==========")
    print("构造签名：")
    print(inspect.signature(event_class))

    print("\n源码：")
    print(inspect.getsource(event_class))


def main():
    inspect_event(ModelCallStartEvent)
    inspect_event(ModelCallEndEvent)
    inspect_event(TextBlockDeltaEvent)


if __name__ == "__main__":
    main()
