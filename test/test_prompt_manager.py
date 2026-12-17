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