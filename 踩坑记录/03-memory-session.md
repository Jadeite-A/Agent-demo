# AgentState、Memory 与 Session

## 1. Agent 上下文记忆

开发中创建了：

```text
test/test_agent_memory.py
```

测试过程：

第一轮：

```text
我叫张三。
```

第二轮：

```text
我刚才告诉你我叫什么名字？
```

Agent 正确回答：

```text
你刚才告诉我你叫张三。
```

开发中检查：

```python
agent.state.context
```

消息数量为 4。

上下文中包含 user、assistant 消息，以及 hint、tool_call、tool_result 等消息块。

结论：

- Agent 自动维护上下文。
- 不应手动重复 append user/assistant 消息。
- 可以通过 `agent.state` 访问状态。

## 2. AgentState 与 Msg

开发中确认：

- AgentState 有 `context: list[Msg]`。
- AgentState 有 session_id 等字段。
- `Agent.state` 是实例属性。
- `agentscope.memory` 不存在，不应使用该导入路径。
- Msg 和 AgentState 支持 `model_dump(mode="json")`。
- Msg 和 AgentState 支持 `model_validate()`。

### Msg 构造函数

本地检查得到：

```text
Msg(
    *,
    name: str,
    content: list[
        TextBlock |
        ThinkingBlock |
        HintBlock |
        ToolCallBlock |
        ToolResultBlock |
        DataBlock
    ],
    role: Literal['user', 'assistant', 'system'],
    id=...,
    metadata=...,
    created_at=...,
    usage=...,
    finished_at=...,
    finished_reason=...,
    structured_output=...,
    error=...
)
```

### AgentState 构造函数

本地检查得到：

```text
AgentState(
    *,
    session_id=...,
    summary=...,
    context: list[Msg]=...,
    reply_context=...,
    permission_context=...,
    tool_context=...,
    tasks_context=...,
    middle_context=...
)
```

## 3. 消息序列化

开发中使用以下结构保存上下文：

```python
session_data = {
    "version": 1,
    "session_id": agent.state.session_id,
    "context": [
        msg.model_dump(mode="json")
        for msg in agent.state.context
    ],
}
```

## 4. 消息恢复

恢复代码：

```python
restored_context = [
    Msg.model_validate(item)
    for item in session_data["context"]
]

return AgentState(
    session_id=session_data["session_id"],
    context=restored_context,
)
```

## 5. 序列化测试记录

`test/test_message_serialization.py` 和 `test/test_message_restore.py` 中记录了相关检查。

测试结果：

| 测试项目 | 结果 |
|---|---|
| 原始消息数量 | 4 |
| JSON 序列化 | 成功 |
| JSON 长度 | 5900 字符 |
| 反序列化消息数量 | 4 |
| text 消息块恢复 | 成功 |
| hint 消息块恢复 | 成功 |
| tool_call 消息块恢复 | 成功 |
| tool_result 消息块恢复 | 成功 |
| AgentState 创建 | 成功 |

## 6. Session 管理

项目实现了：

```text
session_manager.py
```

对话中记录的函数：

```python
save_session(agent, filename="default.json")
load_session(filename="default.json")
clear_session(agent)
list_sessions()
delete_session(filename)
```

会话文件保存在：

```text
sessions/
```

### 保存数据

```python
session_data = {
    "version": 1,
    "session_id": agent.state.session_id,
    "context": [
        msg.model_dump(mode="json")
        for msg in agent.state.context
    ],
}
```

### 会话列表

`list_sessions()` 遍历 `sessions/*.json`，读取：

- filename
- session_id
- message_count

坏文件会被跳过。

### 删除会话

`delete_session()` 删除指定会话文件，不存在时返回 False。

### 路径检查

项目使用 `_get_session_path(filename)` 处理会话文件路径，并进行路径安全校验，避免目录穿越。

曾提出统一在该函数中支持省略 `.json` 后缀，使 save、load、delete 行为一致。该调整在当时对话记录中尚未收到测试结果。

## 7. 命令行会话管理

`main.py` 对话中记录的命令：

| 命令 | 功能 |
|---|---|
| `/new` | 创建新会话 |
| `/save` | 默认保存 default.json |
| `/save 文件名` | 保存指定会话 |
| `/load 文件名` | 加载指定会话 |
| `/sessions` | 列出会话 |
| `/delete 文件名` | 删除指定会话 |
| `/clear` | 清空当前内存状态 |
| `/help` | 显示帮助 |
| `/exit` | 退出程序 |

## 8. 会话测试记录

对话中记录的实际测试：

1. `/help` 正常。
2. 普通对话正常。
3. `/save zhangsan` 最初因文件名必须带 `.json` 出现 ValueError。
4. `/save zhangsan.json` 保存成功。
5. `/new` 创建独立会话。
6. 在李四会话中询问“我叫什么名字”，回答李四。
7. `/save lisi.json` 保存成功。
8. `/load zhangsan.json` 加载成功。
9. 加载后询问姓名，回答张三。

这验证了不同会话的上下文能够区分，并且保存后可以恢复。

## 9. 会话管理边界

开发过程中明确的行为：

- `/clear` 清空内存中的 AgentState，不会删除磁盘文件。
- `/new` 创建新 Agent，不会自动保存旧会话。
- 保存的是聊天上下文，不包括正在执行的工具任务或权限等待状态。

## 10. 待本地验证的收尾建议

对话中曾讨论以下优化：

- 让 `exit`、`quit`、`/exit`、`/quit` 都能退出。
- save、load、delete 统一支持不带 `.json` 的文件名。
- 检查 requirements.txt。
- 检查 README。
- 将 sessions/ 加入 .gitignore。

这些项目没有完整的后续验证记录，因此不标记为已完成。
