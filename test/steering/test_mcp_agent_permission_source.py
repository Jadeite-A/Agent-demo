# 测试目的：查看 Agent 里与工具调用和权限检查相关的方法，定位 MCP 执行前的权限入口。

import inspect

from agentscope.agent import Agent


print("========== Agent 工具调用相关方法 ==========")

for name in dir(Agent):
    if any(word in name.lower() for word in ["tool", "permission", "react"]):
        method = getattr(Agent, name)

        if callable(method):
            print(f"\n方法：{name}")

            try:
                print("签名：", inspect.signature(method))
                print(inspect.getsource(method))
            except (TypeError, OSError) as e:
                print("源码不可读取：", e)


print("\n========== Agent 模块源码位置 ==========")
print(inspect.getfile(Agent))
