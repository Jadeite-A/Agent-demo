
from datetime import datetime, date, timedelta


def get_current_datetime() -> str:
    """获取当前本地日期和时间，返回年月日、星期和时分秒。"""
    return datetime.now().astimezone().strftime(
        "%Y-%m-%d %A %H:%M:%S %Z"
    )


def get_today_date() -> str:
    """获取当前本地日期，返回 YYYY-MM-DD 格式。"""
    return date.today().isoformat()


def get_weekday(date_str: str) -> str:
    """
    获取指定日期是星期几。

    Args:
        date_str: 日期字符串，格式为 YYYY-MM-DD。
    """
    target_date = date.fromisoformat(date_str)

    weekdays = [
        "星期一",
        "星期二",
        "星期三",
        "星期四",
        "星期五",
        "星期六",
        "星期日"
    ]

    return weekdays[target_date.weekday()]


def calculate_date_after_days(days: int) -> str:
    """
    计算从今天开始，指定天数之后的日期。

    Args:
        days: 要增加的天数，可以为正数、零或负数。
    """
    target_date = date.today() + timedelta(days=days)
    return target_date.isoformat()
