import json
from pathlib import Path

from agentscope.state import AgentState


# 会话文件统一保存在项目根目录的 sessions 文件夹
SESSION_DIR = Path(__file__).resolve().parent / "sessions"

def _get_session_path(filename: str) -> Path:
    """规范化会话文件名，并检查路径安全性。"""

    filename = filename.strip()

    if not filename:
        raise ValueError("会话文件名不能为空")

    # 用户未输入后缀时，自动补充 .json
    if not filename.lower().endswith(".json"):
        filename += ".json"

    path = Path(filename)

    # 禁止包含目录路径，避免访问 sessions 目录以外的文件
    if path.name != filename or filename in (".", ".."):
        raise ValueError("会话文件名不能包含目录路径")

    return SESSION_DIR / filename

def save_session(agent, filename: str = "default.json") -> Path:
    """保存 Agent 当前会话。"""
    SESSION_DIR.mkdir(parents=True, exist_ok=True)

    file_path = _get_session_path(filename)

    session_data = {
        "version": 1,
        "session_id": agent.state.session_id,
        "context": [
            msg.model_dump(mode="json")
            for msg in agent.state.context
        ],
    }

    with file_path.open("w", encoding="utf-8") as file:
        json.dump(
            session_data,
            file,
            ensure_ascii=False,
            indent=2,
        )

    return file_path


def load_session(filename: str = "default.json") -> AgentState:
    """从 JSON 文件恢复 AgentState。"""
    file_path = _get_session_path(filename)

    if not file_path.exists():
        raise FileNotFoundError(f"会话文件不存在：{filename}")

    with file_path.open("r", encoding="utf-8") as file:
        session_data = json.load(file)

    if session_data.get("version") != 1:
        raise ValueError("不支持的会话文件版本")

    from agentscope.message import Msg

    restored_context = [
        Msg.model_validate(item)
        for item in session_data["context"]
    ]

    return AgentState(
        session_id=session_data["session_id"],
        context=restored_context,
    )


def clear_session(agent) -> None:
    """清空当前 Agent 的会话状态。"""
    agent.state = AgentState()


def list_sessions() -> list[dict]:
    """获取所有已保存会话的基本信息。"""
    if not SESSION_DIR.exists():
        return []

    sessions = []

    for file_path in sorted(SESSION_DIR.glob("*.json")):
        try:
            with file_path.open("r", encoding="utf-8") as file:
                data = json.load(file)

            sessions.append({
                "filename": file_path.name,
                "session_id": data.get("session_id", ""),
                "message_count": len(data.get("context", [])),
            })

        except (OSError, json.JSONDecodeError, TypeError):
            # 跳过无法读取或格式错误的文件
            continue

    return sessions


def delete_session(filename: str) -> bool:
    """删除指定会话文件，成功返回 True，文件不存在返回 False。"""
    file_path = _get_session_path(filename)

    if not file_path.exists():
        return False

    if not file_path.is_file():
        return False

    file_path.unlink()
    return True