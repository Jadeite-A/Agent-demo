from agentscope.agent import Agent, ReActConfig
from agentscope.message import Msg
from agentscope.state import AgentState

from config.settings import AGENT_NAME
from models.model_factory import create_model
from prompts.prompt_manager import load_system_prompt
from tools.toolkit import create_toolkit
from schemas.response import AgentResponse


def create_assistant(state: AgentState | None = None) -> Agent:
    """创建 Agent，可选择传入已有会话状态。"""
    model = create_model()
    system_prompt = load_system_prompt()
    toolkit = create_toolkit()

    agent = Agent(
        name=AGENT_NAME,
        system_prompt=system_prompt,
        model=model,
        toolkit=toolkit,
        state=state,
        react_config=ReActConfig(max_iters=10),
    )

    return agent


async def run_assistant(agent: Agent, question: str) -> AgentResponse:
    """执行用户请求，并返回结构化结果。"""
    try:
        user_msg = Msg(
            name="user",
            content=[
                {
                    "type": "text",
                    "text": question,
                }
            ],
            role="user",
        )

        response = await agent.reply(
            user_msg,
            structured_schema=AgentResponse,
        )

        structured_data = response.structured_output

        result = AgentResponse.model_validate(structured_data)

        return result

    except Exception as exc:
        return AgentResponse(
            success=False,
            intent="general",
            result="",
            error=f"Agent 执行失败，异常类型：{type(exc).__name__}",
        )