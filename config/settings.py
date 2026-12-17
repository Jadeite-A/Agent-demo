
import os
from pathlib import Path
from dotenv import load_dotenv

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent

# 当前运行环境，默认 development
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()

# 支持的环境
SUPPORTED_ENVS = {"development", "test", "production"}

if APP_ENV not in SUPPORTED_ENVS:
    raise ValueError(
        f"不支持的运行环境：{APP_ENV}，"
        f"可选环境：{', '.join(sorted(SUPPORTED_ENVS))}"
    )

# 根据当前环境加载对应配置文件
ENV_FILE = BASE_DIR / f".env.{APP_ENV}.local"

load_dotenv(ENV_FILE, override=False)

# Prompt 路径
SYSTEM_PROMPT_PATH = BASE_DIR / "prompts" / "system_prompt.txt"

# Skill 目录
SKILLS_DIR = BASE_DIR / "skills"

# DeepSeek 模型配置
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
MODEL_NAME = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# Agent 名称
AGENT_NAME = "AI Agent Assistant"

# 高德地图 MCP 配置
GAODE_API_KEY = os.getenv("GAODE_API_KEY")
