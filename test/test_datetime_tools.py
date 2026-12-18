# 测试目的：直接验证获取当前时间、今天日期、指定日期是星期几，以及按天数推算日期这四个工具。

from tools.datetime_tools import (
    get_current_datetime,
    get_today_date,
    get_weekday,
    calculate_date_after_days
)


def main():
    print("========== 日期时间工具测试 ==========")

    print("\n当前日期时间：")
    print(get_current_datetime())

    print("\n今天的日期：")
    print(get_today_date())

    print("\n2027-01-01 是星期几：")
    print(get_weekday("2027-01-01"))

    print("\n30 天后的日期：")
    print(calculate_date_after_days(30))


if __name__ == "__main__":
    main()
