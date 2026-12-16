from pydantic import BaseModel, Field
from typing import Literal


class AgentResponse(BaseModel):
    model_config = {
        "extra": "forbid"
    }

    """Agent 统一响应结构。"""

    success: bool = Field(
        description="任务是否执行成功"
    )

    # finished_reason: Literal[
    #     "completed",
    #     "interrupted",
    #     "exceed_max_iters",
    #     "error"
    # ] | None  = Field(
    #     description="回复的结束方式"
    # )

    intent: Literal[
        "calculation",
        "task_analysis",
        "general"
    ]= Field(
        description="用户请求的任务类型"
    )

    result: str = Field(
        description="任务处理结果"
    )

    error: str | None = Field(
        default=None,
        description="执行失败时的错误信息"
    )