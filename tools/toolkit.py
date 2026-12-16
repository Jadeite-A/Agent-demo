from agentscope.skill import LocalSkillLoader
from agentscope.tool import FunctionTool, Toolkit
from agentscope.permission import (
    PermissionBehavior,
    PermissionDecision
)

from config.settings import SKILLS_DIR

from tools.calculator import (
    add,
    subtract,
    multiply,
    divide
)

from tools.datetime_tools import (
    get_current_datetime,
    get_today_date,
    get_weekday,
    calculate_date_after_days
)


def create_toolkit() -> Toolkit:
    """创建并返回 Agent 使用的 Toolkit。"""

    # 计算器工具权限：自动允许
    calculator_permission = PermissionDecision(
        behavior=PermissionBehavior.ALLOW,
        message="允许执行本地数学计算"
    )

    # 注册计算器工具
    calculator_tools = [
        FunctionTool(
            add,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        ),
        FunctionTool(
            subtract,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        ),
        FunctionTool(
            multiply,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        ),
        FunctionTool(
            divide,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        )
    ]

    # 注册时间工具
    datetime_tools = [
        FunctionTool(
            get_current_datetime,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        ),
        FunctionTool(
            get_today_date,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        ),
        FunctionTool(
            get_weekday,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        ),
        FunctionTool(
            calculate_date_after_days,
            permission=calculator_permission,
            is_read_only=True,
            is_concurrency_safe=True
        )
    ]

    # 加载 Skill
    skill_loader = LocalSkillLoader(
        directory=str(SKILLS_DIR),
        scan_subdir=True
    )

    # 创建 Toolkit
    toolkit = Toolkit(
        tools=calculator_tools + datetime_tools,
        skills_or_loaders=[skill_loader]
    )

    return toolkit