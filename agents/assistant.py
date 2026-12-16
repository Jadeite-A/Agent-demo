from agentscope.agent import Agent, ReActConfig
from agentscope.message import Msg
from agentscope.state import AgentState
# from agentscope.middleware import SteeringMiddleware, SteeringQueue
# from agentscope.event import ReplyStartEvent

from config.settings import AGENT_NAME
from models.model_factory import create_model
from prompts.prompt_manager import load_system_prompt
from tools.toolkit import create_toolkit
from schemas.response import AgentResponse

# queue = SteeringQueue()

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
        # middlewares=[SteeringMiddleware(queue)],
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

        # response = await agent.reply(
        #     user_msg,
        #     structured_schema=AgentResponse,
        # )
        
        response = None
        # receipt = None
        async for chunk in agent.reply_stream(user_msg, structured_schema=AgentResponse, yield_final_msg=True):
            # if isinstance(chunk, ReplyStartEvent):
            #     # A UI callback can submit input while this reply is active.
            #     receipt = queue.submit(
            #         Msg(name="user", content="Focus on a small team."),
            #         session_id=agent.state.session_id,
            #         reply_id=chunk.reply_id,
            #     )
            if hasattr(chunk, "delta"):
                print(chunk.delta, end="", flush=True)
            else:
                response = chunk

        # if receipt is not None:
        #     print(await receipt.wait())

        result = AgentResponse.model_validate(response.structured_output)

        return result

    except Exception as exc:
        return AgentResponse(
            success=False,
            intent="general",
            result="",
            error=f"Agent 执行失败，异常类型：{type(exc).__name__}",
        )