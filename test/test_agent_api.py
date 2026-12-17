from agentscope.state import AgentState
from agents.assistant import create_assistant
import inspect

print("\n========== 检查 create_assistant ==========")
print(inspect.signature(create_assistant))

print("\n========== 检查 AgentState ==========")
print(inspect.signature(AgentState))