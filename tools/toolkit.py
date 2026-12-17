from agentscope.mcp import MCPClient, HttpMCPConfig
from agentscope.skill import LocalSkillLoader
from agentscope.tool import FunctionTool, Toolkit
from agentscope.permission import (
    PermissionBehavior,
    PermissionDecision,
)

from config.settings import SKILLS_DIR, GAODE_API_KEY

from tools.calculator import (
    add,
    subtract,
    multiply,
    divide,
)

from tools.datetime_tools import (
    get_current_datetime,
    get_today_date,
    get_weekday,
    calculate_date_after_days,
)


# MCP Client 和 Toolkit 在当前进程中复用
_mcp_client: MCPClient | None = None
_toolkit: Toolkit | None = None


async def create_toolkit() -> Toolkit:
    """创建包含本地工具、Skills 和高德 MCP 工具的 Toolkit。"""

    global _mcp_client, _toolkit

    # 已经创建过则直接复用
    if _toolkit is not None:
        return _toolkit

    if not GAODE_API_KEY:
        raise ValueError("未配置 GAODE_API_KEY，请检查 .env 文件。")

    # 本地工具统一权限配置
    local_permission = PermissionDecision(
        behavior=PermissionBehavior.ALLOW,
        message="允许执行本地工具",
    )

    # 计算器工具
    calculator_tools = [
        FunctionTool(
            add,
            permission=local_permission,
            is_read_only=True,
            is_concurrency_safe=True,
        ),
        FunctionTool(
            subtract,
            permission=local_permission,
            is_read_only=True,
            is_concurrency_safe=True,
        ),
        FunctionTool(
            multiply,
            permission=local_permission,
            is_read_only=True,
            is_concurrency_safe=True,
        ),
        FunctionTool(
            divide,
            permission=local_permission,
            is_read_only=True,
            is_concurrency_safe=True,
        ),
    ]

    # 日期时间工具
    datetime_tools = [
        FunctionTool(
            get_current_datetime,
            permission=local_permission,
            is_read_only=True,
            is_concurrency_safe=True,
        ),
        FunctionTool(
            get_today_date,
            permission=local_permission,
            is_read_only=True,
            is_concurrency_safe=True,
        ),
        FunctionTool(
            get_weekday,
            permission=local_permission,
            is_concurrency_safe=True,
        ),
        FunctionTool(
            calculate_date_after_days,
            permission=local_permission,
            is_read_only=True,
            is_concurrency_safe=True,
        ),
    ]

    # 加载 Skills
    skill_loader = LocalSkillLoader(
        directory=str(SKILLS_DIR),
        scan_subdir=True,
    )

    # 创建高德 MCP Client
    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    try:
        # 建立 MCP 连接
        await client.connect()

        # 创建包含本地工具和 MCP 工具的 Toolkit
        toolkit = Toolkit(
            tools=calculator_tools + datetime_tools,
            skills_or_loaders=[skill_loader],
            mcps=[client],
        )

        _mcp_client = client
        _toolkit = toolkit

        print("高德 MCP 连接成功！")
        print("Toolkit 创建成功！")

        return toolkit

    except Exception:
        await client.close()
        raise


def get_mcp_client() -> MCPClient:
    """获取当前 MCP Client。"""

    if _mcp_client is None:
        raise RuntimeError("MCP Client 尚未初始化。")

    return _mcp_client


async def close_toolkit() -> None:
    """关闭 MCP 连接并释放 Toolkit 资源。"""

    global _mcp_client, _toolkit

    if _mcp_client is not None:
        await _mcp_client.close()

    _mcp_client = None
    _toolkit = None
