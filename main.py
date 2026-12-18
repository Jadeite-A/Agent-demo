
from agentscope.agent import Agent
from agentscope.message import Msg
from pydantic import BaseModel
from typing import Type


class CustomAgent(Agent):
    """自定义智能体实验类"""

    def __init__(
        self,
        name,
        system_prompt,
        model,
        toolkit=None,
        **kwargs,
    ):
        super().__init__(
            name=name,
            system_prompt=system_prompt,
            model=model,
            toolkit=toolkit,
            **kwargs,
        )

        self.custom_agent_type = "CustomAgent"

        print(f"[CustomAgent] {self.name} 初始化完成")

    async def reply(
        self,
        inputs=None,
        structured_schema: Type[BaseModel] | None = None,
    ) -> Msg:
        """自定义非流式回复流程"""

        print("[CustomAgent] 开始执行自定义逻辑")

        # 调用父类原有的 Agent 回复机制
        response = await super().reply(
            inputs=inputs,
            structured_schema=structured_schema,
        )

        print("[CustomAgent] 父类回复执行完成")

        return response
