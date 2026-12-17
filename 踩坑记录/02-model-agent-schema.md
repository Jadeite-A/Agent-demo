# DeepSeek、Schema 与 Agent

## 1. 配置文件

文件：`config/settings.py`

```python
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

SYSTEM_PROMPT_PATH = BASE_DIR / "prompts" / "system_prompt.txt"
SKILLS_DIR = BASE_DIR / "skills"

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
MODEL_NAME = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

AGENT_NAME = "AI Agent Assistant"
```

## 2. 环境变量

项目根目录 `.env`：

```env
DEEPSEEK_API_KEY=真实key（仅本机填写）
DEEPSEEK_MODEL=deepseek-chat
```

真实 API Key 只在本机填写，不要发送到聊天中。

## 3. DeepSeek 模型工厂

文件：`models/model_factory.py`

```python
from agentscope.credential import DeepSeekCredential
from agentscope.model import DeepSeekChatModel

from config.settings import DEEPSEEK_API_KEY, MODEL_NAME


def create_model() -> DeepSeekChatModel:
    if not DEEPSEEK_API_KEY:
        raise ValueError(
            "未配置 DEEPSEEK_API_KEY，请检查项目根目录下的 .env 文件"
        )

    credential = DeepSeekCredential(
        api_key=DEEPSEEK_API_KEY
    )

    model = DeepSeekChatModel(
        credential=credential,
        model=MODEL_NAME,
        stream=True
    )

    return model
```

开发记录：

- 已安装 python-dotenv。
- 模型对象创建成功。
- `test/test_model.py` 完成真实对话验证。

## 4. Pydantic Schema

文件：`schemas/response.py`

```python
from pydantic import BaseModel, Field
from typing import Literal


class AgentResponse(BaseModel):
    model_config = {"extra": "forbid"}

    success: bool = Field(
        description="任务是否执行成功"
    )

    intent: Literal[
        "calculation",
        "task_analysis",
        "general"
    ] = Field(
        description="用户请求的任务类型"
    )

    result: str = Field(
        description="任务处理结果"
    )

    error: str | None = Field(
        default=None,
        description="执行失败时的错误信息"
    )
```

字段说明：

| 字段 | 类型 | 说明 |
|---|---|---|
| success | bool | 任务是否执行成功 |
| intent | Literal | 用户请求的任务类型 |
| result | str | 任务处理结果 |
| error | str 或 None | 执行失败时的错误信息 |

### Schema 测试记录

`test/test_schema.py` 已验证：

1. 合法数据可以使用 `model_dump_json(indent=2)` 输出 JSON。
2. `intent="unknown"` 会被 Literal 限制拦截。
3. 额外字段 `debug` 会被 `extra="forbid"` 拦截。

对话中记录的 Pydantic 版本为 2.14。

当前 intent 只有：

- calculation
- task_analysis
- general

曾讨论是否增加 datetime，但没有确认已完成该修改。

## 5. AgentScope 2.0.13 API 检查

开发时曾尝试：

```python
from agentscope.agent import ReActAgent
```

该导入失败。

当前项目使用：

```python
from agentscope.agent import Agent, ReActConfig
```

### Agent 构造函数

本地 inspect 得到：

```text
Agent(
    name: str,
    system_prompt: str,
    model: ChatModelBase,
    toolkit: Toolkit | None = None,
    middlewares: list[Any] | None = None,
    state: AgentState | None = None,
    offloader: Offloader | None = None,
    model_config: ModelConfig | None = None,
    context_config: ContextConfig | None = None,
    react_config: ReActConfig | None = None,
    injection_config: InjectionConfig | None = None
)
```

### ReActConfig

本地 inspect 得到：

```text
ReActConfig(
    max_iters: int = 50,
    structured_output_grace_iters: int = 5,
    stop_on_reject: bool = False,
    interruption_message: str = "...",
    interruption_raise_cancelled_error: bool = False
)
```

### Agent 方法

开发过程中检查到：

- `reply()` 是 coroutine function，需要 await。
- `reply_stream()` 是 async generator。
- `reply()` 最终消息的 `structured_output` 属性是 dict。

## 6. 创建 Agent

文件：`agents/assistant.py`

```python
from agentscope.agent import Agent, ReActConfig
from agentscope.message import Msg
from agentscope.state import AgentState

from config.settings import AGENT_NAME
from models.model_factory import create_model
from prompts.prompt_manager import load_system_prompt
from tools.toolkit import create_toolkit
from schemas.response import AgentResponse


def create_assistant(
    state: AgentState | None = None
) -> Agent:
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


async def run_assistant(
    agent: Agent,
    question: str
) -> AgentResponse:
    """执行用户请求，并返回结构化结果。"""

    try:
        user_msg = Msg(
            name="user",
            content=[
                {"type": "text", "text": question}
            ],
            role="user",
        )

        response = await agent.reply(
            user_msg,
            structured_schema=AgentResponse,
        )

        structured_data = response.structured_output

        result = AgentResponse.model_validate(
            structured_data
        )

        return result

    except Exception as exc:
        return AgentResponse(
            success=False,
            intent="general",
            result="",
            error=(
                f"Agent 执行失败，异常类型："
                f"{type(exc).__name__}"
            ),
        )
```

## 7. 结构化输出验证

调用方式：

```python
response = await agent.reply(
    user_msg,
    structured_schema=AgentResponse,
)

structured_data = response.structured_output

result = AgentResponse.model_validate(
    structured_data
)
```

开发记录：

- `structured_output` 为 dict。
- `AgentResponse.model_validate()` 验证成功。
- 工具执行失败时，Agent 根据工具错误生成失败 JSON。
- 程序级异常由 try/except 兜底。
- 除零失败后，程序仍能继续运行。

## 8. 本模块测试记录

- DeepSeek 模型创建成功。
- DeepSeek 真实对话测试完成。
- Agent 创建成功。
- Agent.reply() 异步调用方式已验证。
- structured_schema=AgentResponse 已验证。
- structured_output 转换为 AgentResponse 成功。
- 除零错误能够返回失败结果。
