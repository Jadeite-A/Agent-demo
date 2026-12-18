# 测试目的：查看 create_assistant 与 AgentState 的构造签名，确认创建助手时可以注入已有会话状态。
from agentscope.state import AgentState
from agents.assistant import create_assistant
import inspect

print("\n========== 检查 create_assistant ==========")
print(inspect.signature(create_assistant))

print("\n========== 检查 AgentState ==========")
print(inspect.signature(AgentState))