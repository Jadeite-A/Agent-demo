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