import os
from pathlib import Path
from dotenv import load_dotenv

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent

# 加载 .env
load_dotenv(BASE_DIR / ".env")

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