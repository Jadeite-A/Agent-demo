
def add(a: float, b: float) -> float:
    """计算两个数字的和。"""
    return a + b


def subtract(a: float, b: float) -> float:
    """计算两个数字的差。"""
    return a - b


def multiply(a: float, b: float) -> float:
    """计算两个数字的乘积。"""
    return a * b


def divide(a: float, b: float) -> float:
    """计算两个数字的商。"""
    if b == 0:
        raise ValueError("除数不能为 0")

    return a / b
