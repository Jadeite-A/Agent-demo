from config.settings import SYSTEM_PROMPT_PATH


def load_system_prompt() -> str:
    """加载系统提示词。"""

    if not SYSTEM_PROMPT_PATH.exists():
        raise FileNotFoundError(
            f"系统提示词文件不存在：{SYSTEM_PROMPT_PATH}"
        )

    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")