# 测试目的：核对项目根目录、系统提示词、Skill 目录、模型名和 Agent 名这些运行配置是否可用。
from config.settings import (
    BASE_DIR,
    SYSTEM_PROMPT_PATH,
    SKILLS_DIR,
    MODEL_NAME,
    AGENT_NAME
)


def main():
    print("========== Agent 配置信息 ==========")

    print("项目根目录：", BASE_DIR)
    print("Prompt 路径：", SYSTEM_PROMPT_PATH)
    print("Skill 目录：", SKILLS_DIR)
    print("模型名称：", MODEL_NAME)
    print("Agent 名称：", AGENT_NAME)

    print("\n========== 路径检查 ==========")

    print("项目根目录存在：", BASE_DIR.exists())
    print("Prompt 文件存在：", SYSTEM_PROMPT_PATH.exists())
    print("Skill 目录存在：", SKILLS_DIR.exists())


if __name__ == "__main__":
    main()