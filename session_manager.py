
import json
import re
from datetime import datetime
from pathlib import Path

from agentscope.state import AgentState


# 会话文件统一保存在项目根目录的 sessions 文件夹
SESSION_DIR = Path(__file__).resolve().parent / "sessions"

# Windows 文件名非法字符
INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

# Windows 保留设备名称
RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def _get_session_path(filename: str) -> Path:
    """规范化会话文件名，并检查路径安全性。"""

    if not isinstance(filename, str):
        raise ValueError("会话名称必须是字符串")

    if not filename or filename != filename.strip():
        raise ValueError("会话名称不能为空，且不能包含首尾空格")

    if filename.lower().endswith(".json"):
        name = filename[:-5]
    else:
        name = filename

    if not name:
        raise ValueError("会话名称不能为空")

    if name in (".", ".."):
        raise ValueError("非法会话名称")

    if INVALID_FILENAME_CHARS.search(name):
        raise ValueError('会话名称不能包含 <>:"/\\|?* 等非法字符')

    if name.endswith((".", " ")):
        raise ValueError("会话名称不能以空格或点结尾")

    if name.split(".")[0].upper() in RESERVED_NAMES:
        raise ValueError("不能使用 Windows 保留名称")

    if len(name) > 100:
        raise ValueError("会话名称不能超过 100 个字符")

    return SESSION_DIR / f"{name}.json"


def generate_session_name() -> str:
    """生成唯一的时间戳会话名称，不包含 .json 后缀。"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = timestamp
    index = 1

    while _get_session_path(name).exists():
        name = f"{timestamp}_{index}"
        index += 1

    return name


def save_session(agent, filename: str) -> Path:
    """保存 Agent 当前会话，供自动保存机制调用。"""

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

    # 先写入临时文件，再原子替换目标文件
    temp_path = file_path.with_suffix(".tmp")

    try:
        with temp_path.open("w", encoding="utf-8") as file:
            json.dump(
                session_data,
                file,
                ensure_ascii=False,
                indent=2,
            )

        temp_path.replace(file_path)

    finally:
        if temp_path.exists():
            temp_path.unlink()

    return file_path


def load_session(filename: str) -> AgentState:
    """从 JSON 文件恢复 AgentState。"""

    file_path = _get_session_path(filename)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"会话文件不存在：{filename}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        session_data = json.load(file)

    if not isinstance(session_data, dict):
        raise ValueError("会话文件格式错误")

    if session_data.get("version") != 1:
        raise ValueError("不支持的会话文件版本")

    if not isinstance(session_data.get("session_id"), str):
        raise ValueError("会话文件缺少有效的 session_id")

    if not isinstance(session_data.get("context"), list):
        raise ValueError("会话文件 context 格式错误")

    from agentscope.message import Msg

    restored_context = [
        Msg.model_validate(item)
        for item in session_data["context"]
    ]

    return AgentState(
        session_id=session_data["session_id"],
        context=restored_context,
    )


def rename_session(old_name: str, new_name: str) -> Path:
    """重命名指定会话，不修改会话内容。"""

    old_path = _get_session_path(old_name)
    new_path = _get_session_path(new_name)

    if old_path == new_path:
        raise ValueError("新旧会话名称相同，无需重命名")

    if not old_path.is_file():
        raise FileNotFoundError(
            f"要重命名的会话不存在：{old_name}"
        )

    if new_path.exists():
        raise FileExistsError(
            f"新会话名称已经存在：{new_name}"
        )

    old_path.rename(new_path)

    return new_path


def clear_session(agent) -> None:
    """清空当前 Agent 的会话状态，同时保留权限配置。"""

    permission_context = agent.state.permission_context

    agent.state = AgentState(
        permission_context=permission_context,
    )


def list_sessions() -> list[dict]:
    """获取所有已保存会话的基本信息。"""

    if not SESSION_DIR.exists():
        return []

    sessions = []

    for file_path in sorted(SESSION_DIR.glob("*.json")):
        try:
            with file_path.open("r", encoding="utf-8") as file:
                data = json.load(file)

            if not isinstance(data, dict):
                continue

            sessions.append({
                "filename": file_path.name,
                "name": file_path.stem,
                "session_id": data.get("session_id", ""),
                "message_count": len(data.get("context", [])),
            })

        except (
            OSError,
            json.JSONDecodeError,
            TypeError,
        ):
            # 跳过无法读取或格式错误的文件
            continue

    return sessions


def delete_session(filename: str) -> bool:
    """删除指定会话文件，成功返回 True，文件不存在返回 False。"""

    file_path = _get_session_path(filename)

    if not file_path.is_file():
        return False

    file_path.unlink()
    return True


def delete_all_sessions() -> int:
    """
    删除 sessions 目录下所有 JSON 会话文件。

    返回成功删除的文件数量。
    """
    if not SESSION_DIR.exists():
        return 0

    deleted_count = 0

    for file_path in SESSION_DIR.glob("*.json"):
        if file_path.is_file():
            file_path.unlink()
            deleted_count += 1

    return deleted_count