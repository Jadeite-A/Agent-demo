# 测试目的：验证提示词管理器能加载系统提示词，并得到非空内容。
from prompts.prompt_manager import load_system_prompt


def main():
    prompt = load_system_prompt()

    print("========== Prompt Manager 测试 ==========")
    print("Prompt 加载成功！")
    print(f"字符长度：{len(prompt)}")

    print("\n========== Prompt 内容 ==========")
    print(prompt)


if __name__ == "__main__":
    main()