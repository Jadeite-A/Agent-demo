# 测试目的：查看 PermissionRule、PermissionBehavior，以及 PermissionEngine 添加规则和匹配 ALLOW、DENY 的源码。

import inspect

from agentscope.permission import (
    PermissionRule,
    PermissionBehavior,
)

from agentscope.permission._engine import PermissionEngine


def main():
    print("========== HITL 确认规则源码检查 ==========")

    print("\n========== 一、PermissionRule ==========")

    print("构造签名：")
    print(inspect.signature(PermissionRule))

    print("\n字段定义：")
    for name, field in PermissionRule.model_fields.items():
        print(
            f"{name}: "
            f"annotation={field.annotation}, "
            f"default={field.default}"
        )

    print("\n========== 二、PermissionBehavior ==========")

    for item in PermissionBehavior:
        print(item.name, "=", item.value)

    print("\n========== 三、PermissionEngine.add_rule ==========")

    print("构造签名：")
    print(inspect.signature(PermissionEngine.add_rule))

    print("\n源码：")
    print(inspect.getsource(PermissionEngine.add_rule))

    print("\n========== 四、PermissionEngine 规则匹配 ==========")

    for method_name in (
        "_check_allow_rules",
        "_check_deny_rules",
        "_rule_matches",
    ):
        method = getattr(PermissionEngine, method_name, None)

        if method is None:
            print(f"\n未找到方法：{method_name}")
            continue

        print(f"\n--- {method_name} ---")
        print(inspect.getsource(method))


if __name__ == "__main__":
    main()
