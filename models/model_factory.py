from agentscope.credential import DeepSeekCredential
from agentscope.model import DeepSeekChatModel

from config.settings import DEEPSEEK_API_KEY, MODEL_NAME


def create_model() -> DeepSeekChatModel:
    """创建 DeepSeek 模型实例。"""

    if not DEEPSEEK_API_KEY:
        raise ValueError(
            "未配置 DEEPSEEK_API_KEY，请检查项目根目录下的 .env 文件"
        )

    credential = DeepSeekCredential(
        api_key=DEEPSEEK_API_KEY
    )

    model = DeepSeekChatModel(
        credential=credential,
        model=MODEL_NAME,
        stream=True
    )

    return model