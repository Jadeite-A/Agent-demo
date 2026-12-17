# Python Agent 智能体开发实战

## 1. 项目介绍

本项目是一个基于 Python 和 AgentScope 开发的 AI Agent Assistant Demo。

项目使用 DeepSeek 模型，实现了工具调用、Skills、Prompt、结构化输出、上下文记忆以及命令行会话管理等功能。

项目开发过程中使用的 AgentScope 版本为 **2.0.13**。

## 2. 项目目标

项目开发涉及以下模块：

1. Tool Calling：计算器工具、日期时间工具。
2. Skills：计算器技能、任务分析技能。
3. Prompt：系统提示词管理。
4. Structured Output：使用 Pydantic 定义严格 JSON 输出结构。
5. Model：接入 DeepSeek 模型。
6. Agent：整合模型、工具、技能和提示词。
7. Memory：实现多轮对话上下文记忆。
8. Session：实现会话保存、恢复、删除和切换。
9. CLI：实现命令行交互。

## 3. 开发环境

| 项目 | 信息 |
|---|---|
| 操作系统 | Windows 10 |
| 终端 | PowerShell |
| 项目目录 | `E:\A-work\demo` |
| Python 环境 | `.venv` |
| AgentScope | `2.0.13` |
| 模型提供商 | DeepSeek |
| 模型名称 | `deepseek-chat` |

## 4. 项目目录

```text
demo/
├── agents/
│   └── assistant.py
├── config/
│   └── settings.py
├── models/
│   └── model_factory.py
├── prompts/
│   ├── system_prompt.txt
│   └── prompt_manager.py
├── schemas/
│   └── response.py
├── skills/
│   ├── calculator/
│   │   └── SKILL.md
│   └── task-analyzer/
│       └── SKILL.md
├── tools/
│   ├── calculator.py
│   ├── datetime_tools.py
│   └── toolkit.py
├── test/
│   ├── test_agent.py
│   ├── test_agent_api.py
│   ├── test_agent_memory.py
│   ├── test_message_serialization.py
│   ├── test_message_restore.py
│   ├── test_session_manager.py
│   └── test_session_manager_features.py
├── sessions/
│   └── *.json
├── session_manager.py
├── .env
└── main.py
```

以上是开发对话中整理出的项目结构。测试目录中的其他阶段性测试文件，以本地实际目录为准。

## 5. 开发阶段

| 阶段 | 内容 |
|---|---|
| 第一阶段 | 创建计算器和日期时间工具 |
| 第二阶段 | 创建和加载 Skills |
| 第三阶段 | 编写系统 Prompt |
| 第四阶段 | 定义 Pydantic Schema |
| 第五阶段 | 接入 DeepSeek |
| 第六阶段 | 创建 Agent |
| 第七阶段 | 实现工具调用和结构化输出 |
| 第八阶段 | 实现上下文记忆 |
| 第九阶段 | 实现消息序列化与恢复 |
| 第十阶段 | 实现会话管理和命令行交互 |

## 6. 运行方式

在项目根目录执行：

```powershell
python main.py
```

运行测试模块：

```powershell
python -m test.test_agent_memory
```

## 7. API Key 配置

在项目根目录创建 `.env` 文件：

```env
DEEPSEEK_API_KEY=填写本机真实API_KEY
DEEPSEEK_MODEL=deepseek-chat
```

API Key 只保存在本机，不要提交到 Git，也不要在聊天中发送。

## 8. 版本说明

本项目使用 AgentScope 2.0.13。

开发过程中曾参考 AgentScope 1.x 文档，因此涉及 API 时，以本项目实际执行的 inspect 结果和测试结果为准。

未经本地验证的版本差异，不作为确定结论。

## 9. 文档索引

- [01-tools-skills-prompts.md](01-tools-skills-prompts.md)
- [02-model-agent-schema.md](02-model-agent-schema.md)
- [03-memory-session.md](03-memory-session.md)
- [04-testing-troubleshooting.md](04-testing-troubleshooting.md)
- [05-接入高德MCP实践记录](05-接入高德MCP实践记录.md)
