# 测试目的：查看 MCPTool、ToolBase.match_rule 和 Toolkit 注册入口，确认参数匹配可以被子类替换。

import inspect

from agentscope.tool import Toolkit
from agentscope.tool._adapters import MCPTool
from agentscope.tool._base import ToolBase


def main():
    print("========== MCPTool 自定义匹配扩展源码检查 ==========")

    print("\n========== 第一阶段：检查 MCPTool 构造方法 ==========")

    print("MCPTool 签名：", inspect.signature(MCPTool))
    print(inspect.getsource(MCPTool.__init__))

    print("\n========== 第二阶段：检查 MCPTool 类结构 ==========")

    print("MRO：")
    for cls in MCPTool.__mro__:
        print(" ", cls)

    print("\n========== 第三阶段：检查 ToolBase.match_rule ==========")

    print("签名：", inspect.signature(ToolBase.match_rule))
    print(inspect.getsource(ToolBase.match_rule))

    print("\n========== 第四阶段：检查 MCPTool 其他相关方法 ==========")

    for method_name in (
        "execute",
        "get_permission_inputs",
    ):
        method = getattr(MCPTool, method_name, None)

        print(f"\n---------- {method_name} ----------")

        if method is None:
            print("不存在")
            continue

        print("定义位置：", method.__qualname__)
        print("签名：", inspect.signature(method))

        try:
            print(inspect.getsource(method))
        except (OSError, TypeError):
            print("无法获取源码")

    print("\n========== 第五阶段：检查 Toolkit 注册方法 ==========")

    for method_name in (
        "register_tool_function",
        "register_tool",
        "remove_tool",
    ):
        method = getattr(Toolkit, method_name, None)

        if method is None:
            continue

        print(f"\n---------- {method_name} ----------")
        print("签名：", inspect.signature(method))

        try:
            print(inspect.getsource(method))
        except (OSError, TypeError):
            print("无法获取源码")

    print("\n========== 检查结束 ==========")


if __name__ == "__main__":
    main()
