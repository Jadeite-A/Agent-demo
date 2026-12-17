from tools.calculator import add, subtract, multiply, divide


print("加法：", add(10, 5))
print("减法：", subtract(10, 5))
print("乘法：", multiply(10, 5))
print("除法：", divide(10, 5))


try:
    divide(10, 0)
except ValueError as e:
    print("异常测试：", e)
