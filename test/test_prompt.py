# 测试目的：验证能按项目路径读出系统提示词文件的全文。
from pathlib import Path


def load_prompt():
    """读取系统提示词。"""

    # 获取项目根目录
    project_root = Path(__file__).resolve().parent.parent

    # 拼接 Prompt 文件路径
    prompt_path = project_root / "prompts" / "system_prompt.txt"

    # 读取文件内容
    prompt = prompt_path.read_text(encoding="utf-8")

    return prompt


if __name__ == "__main__":
    system_prompt = load_prompt()

    print("========== 系统提示词 ==========")
    print(system_prompt)