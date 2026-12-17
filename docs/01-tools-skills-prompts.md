# Tool、Skills 与 Prompt

## 1. Tool：计算器工具

文件：`tools/calculator.py`

```python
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
```

开发记录：

- 四则运算测试通过。
- 除数为 0 时抛出 `ValueError`。
- 异常信息为 `除数不能为 0`。

## 2. Tool：日期时间工具

文件：`tools/datetime_tools.py`

```python
from datetime import datetime, date, timedelta


def get_current_datetime() -> str:
    """获取当前本地日期和时间，返回年月日、星期和时分秒。"""
    return datetime.now().astimezone().strftime(
        "%Y-%m-%d %A %H:%M:%S %Z"
    )


def get_today_date() -> str:
    """获取当前本地日期，返回 YYYY-MM-DD 格式。"""
    return date.today().isoformat()


def get_weekday(date_str: str) -> str:
    """获取指定日期是星期几。"""
    target_date = date.fromisoformat(date_str)

    weekdays = [
        "星期一",
        "星期二",
        "星期三",
        "星期四",
        "星期五",
        "星期六",
        "星期日",
    ]

    return weekdays[target_date.weekday()]


def calculate_date_after_days(days: int) -> str:
    """计算从今天开始，指定天数之后的日期。"""
    target_date = date.today() + timedelta(days=days)
    return target_date.isoformat()
```

开发记录：

- 日期时间工具测试完成。
- Agent 能调用日期时间工具。
- Prompt 中明确要求当前日期、时间、星期及日期计算必须调用对应工具。

## 3. Toolkit API 验证

本地检查代码：

```python
from agentscope.tool import Toolkit
import inspect

print(inspect.signature(Toolkit().call_tool))
```

实际输出：

```text
(tool_call: ToolCallBlock, state: AgentState)
    -> AsyncGenerator[ToolChunk | ToolResponse, None]
```

由此确认：

`Toolkit.call_tool()` 是异步生成器，不能直接使用：

```python
await toolkit.call_tool(tool_call, state)
```

正确遍历方式：

```python
async for chunk in toolkit.call_tool(tool_call, state):
    ...
```

### ToolCallBlock

本地检查得到的构造函数信息：

```text
(*, type='tool_call', id: str, name: str, input: str, ...)
```

其中 `input` 是 JSON 字符串。

### 工具响应

开发中使用：

- `ToolChunk`
- `ToolResponse`

工具调用过程中可能先收到 RUNNING 状态的 ToolChunk，再收到 SUCCESS 状态的 ToolResponse。

最终结果可以从以下位置读取：

```python
ToolResponse.content[0].text
```

## 4. Skills

项目创建了两个 Skill。

### calculator

目录：

```text
skills/calculator/SKILL.md
```

适用场景：

- 数学计算。
- 识别运算类型。
- 选择对应计算工具。
- 传递工具参数。
- 根据工具结果组织回答。
- 除数不能为 0。
- 缺少必要参数时先询问。
- 不得编造计算结果。

### task-analyzer

目录：

```text
skills/task-analyzer/SKILL.md
```

适用场景：

- 复杂任务拆解。
- 分析任务目标。
- 提取关键要求。
- 整理执行步骤。
- 分析依赖关系。
- 说明注意事项。
- 信息不足时询问用户。

### Skill 命名规则

Skill 名称使用小写字母、数字和连字符，不使用下划线。

## 5. 加载 Skill

开发中使用：

```python
LocalSkillLoader(
    directory="skills",
    scan_subdir=True
)
```

加载成功。

`get_skill_instructions()` 可以获取可用 Skill 的名称、描述和目录，但不等于读取完整 SKILL.md。

### 读取完整 Skill

开发中确认内置 Skill viewer 工具名称为：

```text
Skill
```

调用示例：

```python
tool_call = ToolCallBlock(
    id="call_skill_001",
    name="Skill",
    input=json.dumps({"skill": "calculator"})
)

state = AgentState()

async for chunk in toolkit.call_tool(tool_call, state):
    if isinstance(chunk, ToolResponse):
        print(chunk.content[0].text)
```

开发记录：

- 两个 Skill 的完整内容均已成功读取。
- Skill 是指令集合，不是普通业务工具。
- 内置 Skill viewer 用于读取 SKILL.md 的完整内容。

## 6. Toolkit 注册

项目将计算器工具与 Skill loader 组合：

```python
toolkit = Toolkit(
    tools=[
        FunctionTool(add),
        FunctionTool(subtract),
        FunctionTool(multiply),
        FunctionTool(divide),
    ],
    skills_or_loaders=[loader]
)
```

项目还注册了日期时间工具。

计算器和日期时间工具的权限配置记录：

- `PermissionBehavior.ALLOW`
- `is_read_only=True`
- `is_concurrency_safe=True`

开发中发现 FunctionTool 默认权限 ASK 会要求用户确认，因此对纯计算和只读日期工具显式设置 ALLOW。

这不代表文件操作、网络操作等工具也应无条件设置 ALLOW。

## 7. Prompt

文件：`prompts/system_prompt.txt`

```text
你是一个名为 AI Agent Assistant 的智能助手。

你的职责：
1. 理解用户提出的问题和任务。
2. 根据任务判断是否需要使用工具。
3. 当任务符合某个 Skill 的适用场景时，先读取对应的 Skill 文档。
4. 严格遵循 Skill 文档中的执行规则。
5. 如果需要执行计算，必须调用已经注册的计算器工具。
6. 根据工具返回结果组织自然语言回答。

行为规范：
1. 不要编造工具执行结果。
2. 不要在缺少必要参数时擅自猜测。
3. 如果用户提供的信息不完整，应先询问用户。
4. 回答应准确、清晰、简洁。
5. 不要向用户暴露内部工具调用细节，除非用户主动询问。
```

### 结构化输出规范

```text
结构化输出规范：
1. 所有最终结果必须符合 AgentResponse 定义的 JSON 结构。
2. success 表示任务是否真正执行成功。
3. 工具执行成功且结果有效时，success 设置为 true。
4. 工具执行失败时，success 设置为 false。
5. 任务失败时，result 设置为空字符串，error 填写简洁明确的失败原因。
6. 不得把工具执行失败当作成功，也不得编造工具执行结果。
7. 如果无法确定任务类型，intent 设置为 general。

当用户询问当前时间、日期、星期或日期计算时，必须调用对应的日期时间工具。
不要凭模型自身知识猜测当前日期和时间。
```

## 8. 本模块测试记录

- 计算器四则运算测试通过。
- 除零异常测试通过。
- 日期时间工具测试完成。
- LocalSkillLoader 加载成功。
- 两个 Skill 完整内容读取成功。
- Toolkit 与 Skills 组合注册成功。
- Toolkit.call_tool 异步生成器调用方式已通过本地 API 检查。
