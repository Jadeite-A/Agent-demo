# 测试记录、问题排查与版本说明

## 1. 开发环境检查

项目根目录：

```text
E:\A-work\demo
```

虚拟环境：

```text
.venv
```

AgentScope 版本：

```text
2.0.13
```

终端提示符：

```powershell
(.venv) PS E:\A-work\demo>
```

## 2. 测试运行方式

项目采用模块运行方式：

```powershell
python -m test.test_xxx
```

开发过程中曾遇到：

```text
ModuleNotFoundError: No module named 'tools'
```

后续采用从项目根目录运行：

```powershell
python -m test.test_xxx
```

## 3. 关键测试结果

| 测试 | 对话中记录的结果 |
|---|---|
| 计算器工具 | 四则运算通过 |
| 除零异常 | ValueError 正常抛出 |
| 日期时间工具 | 测试完成 |
| Skill 加载 | 成功 |
| Skill 完整内容读取 | 成功 |
| Toolkit 注册 | 成功 |
| Schema 合法数据 | 通过 |
| Schema 非法 intent | 正常拦截 |
| Schema 额外字段 | 正常拦截 |
| DeepSeek 模型 | 创建成功 |
| DeepSeek 对话 | 成功 |
| Agent 创建 | 成功 |
| Agent 结构化输出 | 成功 |
| Agent 多轮记忆 | 成功 |
| Msg 序列化 | 成功 |
| Msg 恢复 | 成功 |
| 会话保存与加载 | 成功 |
| 张三、李四会话隔离 | 测试成功 |

## 4. 开发中遇到的问题

### 4.1 ReActAgent 导入失败

曾尝试：

```python
from agentscope.agent import ReActAgent
```

导入失败。

项目使用的 AgentScope 版本是 2.0.13。

后续本地检查采用：

```python
from agentscope.agent import Agent, ReActConfig
```

项目使用 Agent + ReActConfig 创建 Agent。

### 4.2 Toolkit.call_tool 调用方式错误

本地检查：

```python
from agentscope.tool import Toolkit
import inspect

print(inspect.signature(Toolkit().call_tool))
```

输出表明其返回：

```text
AsyncGenerator[ToolChunk | ToolResponse, None]
```

因此不能直接：

```python
await toolkit.call_tool(tool_call, state)
```

应使用：

```python
async for chunk in toolkit.call_tool(tool_call, state):
    ...
```

### 4.3 FunctionTool 默认 ASK

开发中发现默认权限 ASK 会暂停并要求用户确认。

对于本项目中的纯计算和只读日期工具，设置：

```text
PermissionBehavior.ALLOW
```

同时设置只读和并发安全属性。

### 4.4 agentscope.memory 不存在

开发中确认该导入路径不存在。

本项目通过：

```python
agent.state
```

访问 AgentState 和对话上下文。

### 4.5 exit 被识别为普通对话

测试时输入：

```text
exit
```

被当成普通对话。

输入：

```text
/exit
```

可以退出。

曾建议兼容：

```text
exit
quit
/exit
/quit
```

但没有后续验证记录。

### 4.6 保存会话时必须带 .json

最初输入：

```text
/save zhangsan
```

出现 ValueError。

使用：

```text
/save zhangsan.json
```

保存成功。

之后讨论了将扩展名处理统一放入 `_get_session_path()` 的方案，使 save、load、delete 都能省略 `.json`。当时尚未收到该改动的测试结果。

### 4.7 __pycache__

开发过程中发现：

```text
__pycache__/
```

这是 Python 字节码缓存目录，属于正常现象。

## 5. AgentScope 1.x 与 2.x

项目使用 AgentScope 2.0.13。

开发时参考过 AgentScope 1.x 文档，因此需要注意版本问题。

本项目实际检查过的 2.0.13 API 包括：

- Agent
- ReActConfig
- Toolkit.call_tool
- ToolCallBlock
- ToolResponse
- AgentState
- Msg
- structured_output

其中确认过的情况：

| 项目 | 本项目实际记录 |
|---|---|
| Agent 创建 | 使用 Agent + ReActConfig |
| ReActAgent | 导入尝试失败 |
| reply() | coroutine function，需要 await |
| reply_stream() | async generator |
| Toolkit.call_tool() | async generator |
| Agent 状态 | 通过 agent.state 访问 |
| 消息序列化 | model_dump(mode="json") |
| 消息恢复 | model_validate() |
| 结构化输出 | response.structured_output 为 dict |

本手册不对未通过本地 inspect 或测试确认的 1.x/2.x API 差异作确定性断言。

## 6. 项目安全注意事项

### API Key

`.env` 中保存真实 API Key。

不要：

- 将 API Key 发到聊天中。
- 将 API Key 写入公开代码。
- 将 `.env` 提交到 Git。
- 在日志或截图中暴露密钥。

### 会话文件

会话 JSON 保存在 sessions 目录。

开发过程中曾建议将 sessions/ 加入 .gitignore，避免将个人会话记录上传到 GitHub。

## 7. 项目完成情况

对话中已经完成的核心模块：

- Tool Calling
- Skills
- Prompt
- Pydantic Schema
- DeepSeek 模型接入
- Agent 创建与调用
- 基础异常处理
- AgentState 上下文记忆
- 消息序列化与恢复
- 会话保存、加载、删除
- 命令行会话交互

## 8. 开发过程约定

开发过程中，用户约定：

如果测试后直接回复：

```text
下一步
```

表示当前测试结果符合预期，当前阶段可以视为已验证通过。

整理开发记录时，直接参考该阶段的代码、测试命令、预期输出和已验证结论，不需要反复要求用户确认。

---

**文档说明：** 本文件只整理开发对话中明确出现的测试、问题和结论。没有实际测试记录的建议，不标记为已完成。
