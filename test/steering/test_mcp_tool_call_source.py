# 测试目的：查看 ToolCallBlock 的字段和 Toolkit.call_tool 的实现，确认一次工具调用请求的数据结构。

import inspect

from agentscope.tool import Toolkit
from agentscope.message._block import ToolCallBlock


print("========== ToolCallBlock 检查 ==========")

print("构造签名：")
print(inspect.signature(ToolCallBlock))

print("\n字段定义：")
if hasattr(ToolCallBlock, "model_fields"):
    for name, field in ToolCallBlock.model_fields.items():
        print(f"{name}: {field.annotation}")
        print(f"  默认值: {field.default}")

print("\n========== Toolkit.call_tool 源码 ==========")

print(inspect.getsource(Toolkit.call_tool))
