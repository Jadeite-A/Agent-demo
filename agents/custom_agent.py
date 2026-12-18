
from typing import Type

from pydantic import BaseModel

from agentscope.agent import Agent
from agentscope.message import Msg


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

    def _preprocess_msg(self, msg: Msg) -> Msg:
        """预处理输入消息"""

        processed_msg = msg.model_copy(deep=True)

        for block in processed_msg.content:
            if block.type == "text":
                block.text = block.text.strip()

        return processed_msg

    def _postprocess_response(self, response: Msg) -> Msg:
        """后处理 Agent 回复"""

        print("\n[CustomAgent] 开始执行回复后处理")

        # 优先获取结构化输出中的业务结果
        structured_output = response.structured_output

        if structured_output is not None:
            result = structured_output.get("result")
            reply_text = result if isinstance(result, str) else ""
        else:
            # 没有结构化输出时，使用普通文本回复
            reply_text = response.get_text_content()

        # 检查回复是否为空
        if not reply_text or not reply_text.strip():
            print("[CustomAgent] 警告：Agent 回复内容为空")
        else:
            print("[CustomAgent] 回复内容检查通过")

        # 统计回复字符数
        print(f"[CustomAgent] 回复字符数：{len(reply_text)}")

        # 返回原始回复对象，不修改回复内容
        return response

    async def reply(
        self,
        inputs=None,
        structured_schema: Type[BaseModel] | None = None,
    ) -> Msg:
        """自定义回复执行流程"""

        print("[CustomAgent] 开始执行自定义逻辑")

        # 输入预处理
        if isinstance(inputs, Msg):
            inputs = self._preprocess_msg(inputs)

            user_text = inputs.get_text_content()

            print(f"[CustomAgent] 收到用户消息：{user_text}")
            print(f"[CustomAgent] 输入字符数：{len(user_text)}")

        elif isinstance(inputs, list):
            processed_inputs = []

            for msg in inputs:
                if isinstance(msg, Msg):
                    processed_msg = self._preprocess_msg(msg)
                    processed_inputs.append(processed_msg)

                    user_text = processed_msg.get_text_content()

                    print(f"[CustomAgent] 收到用户消息：{user_text}")
                    print(f"[CustomAgent] 输入字符数：{len(user_text)}")
                else:
                    processed_inputs.append(msg)

            inputs = processed_inputs

        # 调用父类回复机制
        response = await super().reply(
            inputs=inputs,
            structured_schema=structured_schema,
        )

        print("[CustomAgent] 父类回复执行完成")

        # 回复后处理
        response = self._postprocess_response(response)

        return response
