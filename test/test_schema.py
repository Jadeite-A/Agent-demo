# 测试目的：验证 AgentResponse 能接受合法结构化数据，并拒绝带有未定义字段的数据。
from schemas.response import AgentResponse


def main():
    # 1. 测试合法数据
    response = AgentResponse(
        success=True,
        intent="calculation",
        result="125 × 36 = 4500",
        error=None
    )

    print("========== 合法数据 ==========")
    print(response.model_dump_json(indent=2))

    # 2. 测试非法数据
    print("\n========== 非法数据 ==========")

    try:
        AgentResponse(
            success=True,
            intent="calculation",
            result="4500",
            error=None,
            debug="不允许的字段"
        )
    except Exception as e:
        print("数据校验失败：")
        print(e)


if __name__ == "__main__":
    main()