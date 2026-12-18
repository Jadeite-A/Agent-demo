# 测试目的：验证模型工厂能创建 DeepSeek 对话模型，并核对模型名称与类型。
from models.model_factory import create_model
from config.settings import MODEL_NAME


def main():
    model = create_model()

    print("========== DeepSeek 模型初始化 ==========")
    print("模型创建成功！")
    print("模型名称：", MODEL_NAME)
    print("模型类型：", type(model).__name__)


if __name__ == "__main__":
    main()