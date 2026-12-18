# HITL 权限规则与自定义 MCPTool 专项研究

- 实验日期：2026-12-18
- AgentScope 版本：2.0.13
- Python 版本：3.15
- 模型：DeepSeek
- MCP 服务：高德地图 MCP

## 一、专项研究概述

### 1.1 研究目标

本专项主要研究 AgentScope 2.0.13 中的权限控制机制，以及如何扩展 MCPTool 的参数匹配能力。

本次研究包括：

1. PermissionRule 的结构。
2. PermissionBehavior 的行为类型。
3. PermissionEngine 的规则管理。
4. DENY、ASK、ALLOW 的优先级。
5. 权限规则的添加和删除。
6. AgentState 中权限规则的保存和恢复。
7. MCPTool 默认匹配行为。
8. 自定义 MCPTool 注册。
9. 自定义参数匹配。
10. 多参数组合规则。
11. 动态添加和撤销权限规则。
12. 自定义规则序列化和恢复。
13. 自定义参数规则与权限优先级组合。

本次实验不继续扩展通配符、正则表达式或复杂策略语言。

### 1.2 测试目录

```text
test/hitl/
```

权限相关测试统一放在该目录，不放在 `test/steering/`。

---

## 二、PermissionRule 与 PermissionBehavior

### 2.1 PermissionRule

实际探测到的构造参数：

```python
PermissionRule(
    tool_name: str,
    rule_content: str | None,
    behavior: PermissionBehavior,
    source: str,
)
```

参数说明：

| 参数 | 含义 |
|---|---|
| `tool_name` | 规则对应的工具名称 |
| `rule_content` | 规则匹配内容 |
| `behavior` | 权限行为 |
| `source` | 规则来源 |

### 2.2 PermissionBehavior

本次探测到四种行为：

| 行为 | 含义 |
|---|---|
| `ALLOW` | 允许工具执行 |
| `DENY` | 拒绝工具执行 |
| `ASK` | 要求人工确认 |
| `PASSTHROUGH` | 透传 |

其中 `PermissionEngine.add_rule()` 对 ALLOW、DENY、ASK 分别追加到对应规则集合。

PASSTHROUGH 不会通过该方法存入这三类规则列表。

### 2.3 规则存储结构

PermissionEngine 使用 PermissionContext 管理权限规则。

主要字段：

```python
context.allow_rules
context.deny_rules
context.ask_rules
```

规则按工具名称存储。

因此，同一个工具可以拥有多条 ALLOW、DENY 或 ASK 规则。

`add_rule()` 是追加操作，不是覆盖操作。

---

## 三、PermissionEngine 权限判断机制

### 3.1 默认检查顺序

根据 AgentScope 2.0.13 源码探测，默认权限判断路径的检查顺序为：

```text
检查 DENY
    |
    v
检查 ASK
    |
    v
检查只读快速放行路径
    |
    v
检查工具自身权限
    |
    v
检查 ALLOW
    |
    v
默认要求人工确认
```

### 3.2 权限优先级

本次实际测试确认：

```text
DENY > ASK > ALLOW
```

含义：

- DENY 匹配时直接拒绝。
- ASK 匹配时要求人工确认。
- ALLOW 匹配时允许自动执行。
- 如果没有匹配的授权规则，则进入默认确认流程。

注意，这里描述的是本次测试覆盖的默认权限决策路径，不应直接泛化到所有自定义 PermissionEngine 或其他权限中间件。

---

## 四、权限规则添加与删除

### 4.1 添加规则

使用：

```python
agent._engine.add_rule(rule)
```

示例：

```python
rule = PermissionRule(
    tool_name="mcp__amap_maps__maps_direction_walking",
    rule_content=None,
    behavior=PermissionBehavior.ALLOW,
    source="test_allow",
)

agent._engine.add_rule(rule)
```

### 4.2 删除规则

本次探测未发现 PermissionEngine 提供公开的：

```text
remove_rule()
delete_rule()
clear_rules()
```

因此实验中直接操作 PermissionContext 中的规则集合。

删除 ALLOW：

```python
rules = agent._engine.context.allow_rules.get(
    tool_name,
    [],
)

if rule in rules:
    rules.remove(rule)

if not rules:
    agent._engine.context.allow_rules.pop(
        tool_name,
        None,
    )
```

删除 DENY、ASK 时分别操作：

```python
agent._engine.context.deny_rules
agent._engine.context.ask_rules
```

需要注意：

这种方式属于对内部规则容器的直接操作，不是官方公开撤销 API。

### 4.3 DENY 优先于 ALLOW

测试文件：

`test/hitl/test_hitl_deny_over_allow.py`

实际结果：

```text
ALLOW 规则数量：1
DENY 规则数量：1

工具结果状态：denied
人工确认事件数量：0
拒绝执行数量：1
成功执行数量：0

测试通过：DENY 优先于 ALLOW。
```

### 4.4 ASK 优先于 ALLOW

测试文件：

`test/hitl/test_hitl_ask_over_allow.py`

实际结果：

```text
人工确认事件数量：1
工具结果事件数量：0

测试通过：ASK 优先于 ALLOW。
```

该测试验证 ASK 不会被 ALLOW 绕过。

### 4.5 DENY 优先于 ASK 和 ALLOW

测试文件：

`test/hitl/test_hitl_deny_over_ask.py`

实际结果：

```text
工具结果状态：denied
人工确认事件数量：0

测试通过：DENY 优先于 ASK 和 ALLOW。
```

### 4.6 删除 DENY 后 ASK 生效

测试文件：

`test/hitl/test_hitl_remove_deny_reveal_ask.py`

实际结果：

```text
删除后 DENY 规则：{}
剩余 ASK 规则：test_ask

人工确认事件数量：1

测试通过：删除 DENY 后，ASK 规则生效。
```

### 4.7 删除 ASK 后 ALLOW 生效

测试文件：

`test/hitl/test_hitl_remove_ask_reveal_allow.py`

实际结果：

```text
剩余 ASK 规则：{}

工具结果状态：success
人工确认事件数量：0

测试通过：删除 DENY 和 ASK 后，ALLOW 规则生效。
```

---

## 五、AgentState 权限规则持久化

### 5.1 AgentState 结构

实际探测到的 AgentState 包含：

```python
class AgentState(BaseModel):
    session_id: str
    summary: str | list[TextBlock | DataBlock]
    context: list[Msg]
    reply_context: ReplyContext
    permission_context: PermissionContext
    tool_context: ToolContext
    tasks_context: TaskContext
    middle_context: dict[str, Any]
```

其中：

```python
permission_context: PermissionContext
```

是正式状态字段。

### 5.2 AgentState 与 PermissionEngine Context

实际测试观察到：

```text
Engine Context 与 AgentState Context 是否为同一实例： True
```

说明在该 Agent 实例中：

```python
agent._engine.context
```

与：

```python
agent.state.permission_context
```

引用同一个 PermissionContext 对象。

因此，通过 Engine 添加规则后，AgentState 也会同步体现规则变化。

### 5.3 序列化与恢复

使用：

```python
state_json = agent.state.model_dump_json()
```

恢复：

```python
restored_state = AgentState.model_validate_json(
    state_json
)
```

测试文件：

`test/hitl/test_hitl_rule_state_restore.py`

实际结果：

```text
Agent 1 ALLOW 规则数量：1

序列化成功
JSON 长度：1221
是否包含目标工具名称：True

恢复后的 AgentState：
<class 'agentscope.state._state.AgentState'>

恢复后的 ALLOW 规则数量：1

Agent 是否为同一实例：False
PermissionEngine 是否为同一实例：False

Agent 1 ALLOW 规则数量：1
Agent 2 ALLOW 规则数量：1

结果：新 Agent 已恢复 ALLOW 规则。
```

### 5.4 恢复后的实际权限判断

测试文件：

`test/hitl/test_hitl_rule_state_restore_effect.py`

实际结果：

```text
Agent 1 ALLOW 规则数量：1
序列化成功
JSON 长度：1221

恢复后的 ALLOW 规则数量：1
是否为同一实例：False

Agent 2 ALLOW 规则数量：1

工具执行状态： success
回复结束状态： completed

人工确认事件数量：0
工具结果事件数量：1
成功执行数量：1
拒绝执行数量：0

是否观察到目标工具的确认事件：False

测试通过：恢复后的 ALLOW 规则生效。
```

结论：

权限规则不仅可以被序列化，还能在新 Agent 中继续参与权限判断。

---

## 六、MCPTool 默认匹配机制

### 6.1 MCPTool 的继承关系

实际探测到：

```text
MCPTool
  |
  v
ToolBase
  |
  v
ABC
  |
  v
object
```

原始 MCPTool 没有覆写 `match_rule()`，使用 ToolBase 的默认实现。

### 6.2 默认 match_rule

实际源码：

```python
async def match_rule(self, rule_content, tool_input):
    return rule_content is None
```

因此：

| rule_content | 默认结果 |
|---|---|
| `None` | True |
| 非空字符串 | False |

### 6.3 空字符串的特殊情况

PermissionEngine 的匹配路径会先检查：

```python
if not rule.rule_content:
    return True
```

所以：

- 直接调用 MCPTool 的 `match_rule("")`，结果是 False。
- 经过 PermissionEngine 判断时，空字符串会被前置逻辑直接视为匹配。

这是两个不同执行路径的行为，不应混淆。

### 6.4 步行规划工具参数

本次测试使用：

```text
mcp__amap_maps__maps_direction_walking
```

参数包括：

```text
origin
destination
```

ToolBase 的 `get_permission_inputs()` 在本次测试中返回：

```python
[tool_input]
```

---

## 七、自定义 MCPTool 注册

### 7.1 为什么要自定义 MCPTool

原始 MCPTool 对非空 `rule_content` 默认不支持具体参数内容匹配。

为了实现：

```text
origin=108.947740,34.259968
```

这种参数级授权规则，需要自定义 MCPTool，并覆写：

```python
match_rule()
```

### 7.2 MCPTool 构造函数

实际探测到的构造签名：

```python
MCPTool(
    mcp_name,
    tool,
    client_gen=None,
    session=None,
    timeout=None,
    middlewares=None,
    stream_progress=False,
    trust_annotations=True,
)
```

本次实验通过继承 MCPTool 构造自定义工具。

### 7.3 自定义 MCPTool 实现

实际使用的实现：

```python
class CustomMCPTool(MCPTool):
    """支持参数匹配的自定义 MCPTool。"""

    async def match_rule(self, rule_content, tool_input):
        if rule_content is None:
            return True

        conditions = rule_content.split("&")

        for condition in conditions:
            key, separator, expected_value = condition.partition("=")

            if not separator:
                return False

            if tool_input.get(key) != expected_value:
                return False

        return True
```

规则格式：

```text
origin=108.947740,34.259968&destination=108.964203,34.218530
```

其中：

- `&` 表示多个条件之间使用 AND。
- 每个条件使用 `key=value`。
- 参数值采用字符串精确比较。
- 任意一个条件不匹配，整条规则就不匹配。

### 7.4 MCPClient 与 Toolkit 注册过程

实验发现：

- Toolkit 初始化时，MCP Client 位于工具组的 `mcps` 中。
- 普通工具位于工具组的 `tools` 中。
- Toolkit 获取可用工具时，会从 MCP Client 获取工具包装对象。
- 如果只向普通工具列表加入同名自定义工具，MCP Client 仍可能提供原始工具并覆盖自定义实例。

因此，需要移除原 MCP Client，再注册替换后的工具列表。

### 7.5 注册代码

实际测试采用的注册模式：

```python
async def register_custom_tools(agent):
    client = get_mcp_client()
    toolkit = agent.toolkit

    original_tools = await client.list_tools()
    registered_tools = []

    for tool in original_tools:
        if tool.name == WALKING_TOOL:
            tool = CustomMCPTool(
                mcp_name=client.name,
                tool=tool._tool,
                client_gen=client._get_client_gen,
                timeout=client.execution_timeout,
                stream_progress=client.stream_progress,
                trust_annotations=client.trust_annotations,
            )

        registered_tools.append(tool)

    basic_group = next(
        group for group in toolkit.tool_groups
        if group.name == "basic"
    )

    basic_group.mcps = [
        mcp for mcp in basic_group.mcps
        if mcp is not client
    ]

    await toolkit.add_tool(registered_tools)
```

注意：该实现使用了 AgentScope 2.0.13 的内部属性，不属于稳定公开扩展接口。

涉及：

```text
tool._tool
client._get_client_gen
client.execution_timeout
client.stream_progress
client.trust_annotations
basic_group.mcps
basic_group.tools
```

### 7.6 注册测试结果

测试文件：

`test/hitl/test_hitl_custom_mcp_tool_register.py`

实际结果：

```text
获取工具数量：15
原始工具数量：15
替换后工具数量：15

自定义工具类型：
<class '__main__.CustomMCPTool'>

剩余 MCP Client 数量：0
注册工具数量：23

获取工具类型：
<class '__main__.CustomMCPTool'>

是否为自定义实例：True
匹配结果：True
不匹配结果：False

权限检查工具类型：
<class '__main__.CustomMCPTool'>

是否为自定义实例：True

测试通过：自定义 MCPTool 已注册并被 Agent 获取。
```

结论：

自定义 MCPTool 已成功进入 Toolkit，权限检查路径获取到的也是自定义实例。

---

## 八、自定义参数权限规则执行

### 8.1 单参数匹配测试

测试文件：

`test/hitl/test_hitl_custom_mcp_rule_execution.py`

测试规则：

```text
origin=108.947740,34.259968
```

实际验证：

- 参数匹配时，自动执行。
- 参数不匹配时，触发人工确认。

实际结果：

```text
参数不匹配：

触发人工确认事件
待确认工具：
mcp__amap_maps__maps_direction_walking

测试自动拒绝本次工具调用

工具执行状态： denied
人工确认事件数量： 1
工具成功执行数量： 0
工具拒绝数量： 1

参数匹配：

工具执行状态： success
人工确认事件数量： 0
工具成功执行数量： 1
工具拒绝数量： 0

参数不匹配，是否要求人工确认： True
参数匹配，是否自动执行成功： True

测试通过：自定义参数规则已影响实际权限判断。
```

### 8.2 多参数 AND 规则

规则一：

```text
origin=108.947740,34.259968&destination=108.964203,34.218530
```

规则二：

```text
origin=108.950000,34.250000
```

验证三个场景：

| 场景 | 预期结果 |
|---|---|
| 出发点和目的地同时匹配 | 自动执行 |
| 只匹配第二条规则的出发点 | 自动执行 |
| 没有匹配任何规则 | 人工确认 |

实际结果：

```text
场景一：出发点和目的地同时匹配

工具执行状态： success
人工确认次数： 0
成功执行次数： 1

场景二：只匹配出发点

工具执行状态： success
人工确认次数： 0
成功执行次数： 1

场景三：没有匹配任何规则

触发人工确认事件
自动拒绝本次调用

工具执行状态： denied
人工确认次数： 1
成功执行次数： 0
拒绝执行次数： 1

组合参数匹配： True
单参数匹配： True
全部不匹配： True

测试通过：多参数组合权限规则工作正常。
```

结论：

```text
同一规则内部：AND

多条 ALLOW 规则之间：OR
```

---

## 九、自定义规则动态添加和撤销

### 9.1 测试目标

测试文件：

`test/hitl/test_hitl_custom_mcp_rule_dynamic.py`

验证运行中的 Agent 是否能够动态添加和撤销参数级权限规则。

### 9.2 测试过程

1. 创建 Agent。
2. 注册自定义 MCPTool。
3. 添加 ALLOW 规则。
4. 使用匹配参数调用工具。
5. 删除 ALLOW 规则。
6. 再次使用相同参数调用工具。

### 9.3 实际结果

```text
添加后 ALLOW 规则数量：1

删除规则前：匹配参数自动执行

工具执行状态： success
人工确认次数： 0
成功执行次数： 1
拒绝执行次数： 0

删除后 ALLOW 规则数量： 0

删除规则后：相同参数重新要求人工确认

触发人工确认事件
待确认工具：
mcp__amap_maps__maps_direction_walking

自动拒绝本次调用

工具执行状态： denied
人工确认次数： 1
成功执行次数： 0
拒绝执行次数： 1

添加规则后自动执行： True
规则成功删除： True
删除后重新要求确认： True

测试通过：动态添加和撤销权限规则正常。
```

结论：

权限规则可以在 Agent 运行期间动态修改，无需重建 Agent 或重新注册工具。

---

## 十、自定义权限规则序列化与恢复

### 10.1 测试目标

测试文件：

`test/hitl/test_hitl_custom_mcp_rule_restore.py`

本次测试不只验证普通 ALLOW 规则，而是验证自定义参数规则能否完整恢复。

### 10.2 测试过程

```text
Agent 1
  |
  v
注册 CustomMCPTool
  |
  v
添加参数级 ALLOW 规则
  |
  v
序列化 AgentState
  |
  v
恢复 AgentState
  |
  v
创建 Agent 2
  |
  v
重新注册 CustomMCPTool
  |
  v
验证参数匹配和不匹配
```

### 10.3 序列化代码

```python
state_json = agent1.state.model_dump_json()

restored_state = AgentState.model_validate_json(
    state_json
)

agent2 = await create_assistant(
    state=restored_state,
)
```

### 10.4 实际测试结果

```text
Agent 1 ALLOW 规则数量：1

规则内容：
origin=108.947740,34.259968&destination=108.964203,34.218530

序列化成功
JSON 长度：1285
是否包含目标工具名称：True

恢复后的 AgentState：
<class 'agentscope.state._state.AgentState'>

恢复后的 ALLOW 规则数量：1

Agent 2 创建成功
Agent 是否为同一实例：False

Agent 2 ALLOW 规则数量：1

恢复后的规则匹配测试：

工具执行状态： success
人工确认次数： 0
成功执行次数： 1
拒绝执行次数： 0

恢复后的规则不匹配测试：

触发人工确认事件
待确认工具：
mcp__amap_maps__maps_direction_walking

自动拒绝本次调用

工具执行状态： denied
人工确认次数： 1
成功执行次数： 0
拒绝执行次数： 1

权限规则恢复成功： True
匹配参数自动执行： True
不匹配参数要求确认： True

测试通过：自定义参数权限规则可以序列化恢复并生效。
```

### 10.5 重要结论

AgentState 保存的是权限规则状态，不会自动保存自定义 Python 类的实现。

因此：

```text
恢复 AgentState
       |
       v
创建新 Agent
       |
       v
重新注册 CustomMCPTool
       |
       v
自定义参数规则继续生效
```

不能只恢复 AgentState 而不注册自定义 MCPTool，否则无法保证参数级匹配逻辑继续存在。

---

## 十一、自定义参数规则与权限优先级组合

### 11.1 测试目标

测试文件：

`test/hitl/test_hitl_custom_mcp_rule_priority.py`

本次将之前验证的自定义参数匹配能力与权限优先级组合。

为同一个工具添加：

- ALLOW 规则
- ASK 规则
- DENY 规则

三条规则使用相同参数条件。

### 11.2 第一阶段：DENY + ASK + ALLOW

实际结果：

```text
工具执行状态： denied

人工确认次数： 0
成功执行次数： 0
拒绝执行次数： 1

DENY 优先级验证： True
```

说明 DENY 优先于 ASK 和 ALLOW。

### 11.3 第二阶段：删除 DENY

删除 DENY 后：

```text
触发人工确认事件

自动拒绝本次调用

工具执行状态： denied

人工确认次数： 1
成功执行次数： 0
拒绝执行次数： 1

ASK 优先级验证： True
```

说明删除 DENY 后，ASK 重新生效。

### 11.4 第三阶段：删除 ASK

删除 ASK 后：

```text
工具执行状态： success

人工确认次数： 0
成功执行次数： 1
拒绝执行次数： 0

ALLOW 自动放行验证： True
```

后续修正异步工具移除问题后，重新运行观察到：

```text
工具执行状态： success
工具执行状态： success
工具执行状态： success

人工确认次数： 0
成功执行次数： 3
拒绝执行次数： 0
```

这说明该轮 Agent 回复中实际产生了三次成功工具调用。统计时不能假设一次回复只会执行一次工具。

### 11.5 第四阶段：参数不匹配

实际结果：

```text
触发人工确认事件

自动拒绝本次调用

工具执行状态： denied

人工确认次数： 1
成功执行次数： 0
拒绝执行次数： 1

参数不匹配要求确认： True
```

### 11.6 测试结论

```text
DENY 优先于 ASK 和 ALLOW：True
删除 DENY 后 ASK 生效：True
删除 ASK 后 ALLOW 生效：True
参数不匹配要求人工确认：True

测试通过：自定义 MCP 参数权限优先级正常。
```

最终确认：

自定义 MCPTool 的参数匹配能力与 AgentScope 原有的权限优先级机制可以协同工作。

### 11.7 异步移除工具的问题

第一次运行时出现：

```text
RuntimeWarning: coroutine 'Toolkit.remove_tool' was never awaited
```

原因是 `Toolkit.remove_tool()` 是异步方法，调用时遗漏了 `await`。

错误写法：

```python
toolkit.remove_tool(tool.name)
```

正确写法：

```python
await toolkit.remove_tool(tool.name)
```

修正后重新运行：

- 警告消失。
- 重复工具覆盖日志消失。
- 四项优先级验证仍然全部通过。

---

## 十二、权限专项测试文件汇总

### 12.1 权限规则生命周期和状态

| 文件 | 测试内容 |
|---|---|
| `test_hitl_rule_lifecycle.py` | 权限规则生命周期 |
| `test_hitl_state_permission_source.py` | AgentState 权限状态源码 |
| `test_hitl_rule_state_restore.py` | 权限规则序列化和恢复 |
| `test_hitl_rule_state_restore_effect.py` | 恢复后权限规则实际生效 |
| `test_hitl_permission_rule_remove_source.py` | 规则删除 API 探测 |
| `test_hitl_permission_rule_remove_effect.py` | 规则删除后的状态变化 |
| `test_hitl_permission_rule_remove_effect_execution.py` | 删除后实际权限判断变化 |

### 12.2 权限优先级

| 文件 | 测试内容 |
|---|---|
| `test_hitl_deny_over_allow.py` | DENY 优先于 ALLOW |
| `test_hitl_ask_over_allow.py` | ASK 优先于 ALLOW |
| `test_hitl_deny_over_ask.py` | DENY 优先于 ASK |
| `test_hitl_remove_deny_reveal_ask.py` | 删除 DENY 后 ASK 生效 |
| `test_hitl_remove_ask_reveal_allow.py` | 删除 ASK 后 ALLOW 生效 |

### 12.3 规则内容和 MCP 匹配

| 文件 | 测试内容 |
|---|---|
| `test_hitl_rule_content_source.py` | 规则内容源码探测 |
| `test_hitl_mcp_match_rule_source.py` | MCPTool 默认 match_rule |
| `test_hitl_mcp_rule_content_match.py` | MCP 规则内容匹配 |
| `test_hitl_mcp_custom_match_source.py` | 自定义匹配方法源码探测 |

### 12.4 MCPTool 注册和自定义参数匹配

| 文件 | 测试内容 |
|---|---|
| `test_hitl_mcp_toolkit_register_source.py` | Toolkit 注册机制源码 |
| `test_hitl_mcp_tool_registration_flow.py` | MCP 工具注册流程 |
| `test_hitl_mcp_list_tools_source.py` | MCP Client 工具列表机制 |
| `test_hitl_custom_mcp_tool_register.py` | 自定义 MCPTool 注册 |
| `test_hitl_custom_mcp_rule_execution.py` | 参数匹配实际执行 |
| `test_hitl_custom_mcp_rule_dynamic.py` | 动态添加和撤销规则 |
| `test_hitl_custom_mcp_rule_restore.py` | 自定义规则序列化和恢复 |
| `test_hitl_custom_mcp_rule_priority.py` | 自定义参数规则优先级 |

---

## 十三、实现边界与注意事项

### 13.1 内部属性依赖

本次自定义 MCPTool 注册使用了：

```text
tool._tool
client._get_client_gen
client.execution_timeout
client.stream_progress
client.trust_annotations
toolkit.tool_groups
basic_group.mcps
basic_group.tools
```

这些属性在 AgentScope 2.0.13 当前实验环境中可用，但不应当视为稳定公开 API。

后续升级 AgentScope 时，需要重新检查：

- MCPTool 构造函数。
- MCPClient 工具包装方式。
- Toolkit 工具注册方式。
- MCP Client 与普通工具的优先级关系。

### 13.2 规则删除接口

本次未发现公开的 PermissionEngine 规则删除 API。

目前实验采用直接修改 PermissionContext 内部规则列表的方式。

如果将此方案用于正式项目，建议封装统一的规则管理方法，并在框架升级时进行兼容性测试。

### 13.3 参数匹配能力边界

本次自定义匹配实现只支持：

```text
key=value
```

以及：

```text
condition1&condition2
```

即：

- 字符串精确匹配。
- 同一规则内部 AND。
- 多条规则之间 OR。

以下能力没有纳入本次实现：

- 通配符。
- 正则表达式。
- 数值范围。
- 参数类型转换。
- 嵌套对象路径。
- 复杂逻辑表达式。

### 13.4 多次工具调用

一次 Agent 回复可能产生多个工具调用。

因此测试中应该统计所有 `ToolResultEndEvent`，不能默认只会出现一个工具结果事件。

### 13.5 资源清理

本次测试通过项目的：

```python
await close_toolkit()
```

关闭 MCP Toolkit。

使用模块级 MCP Client 单例时，需要特别注意测试之间的连接生命周期，避免重复连接和重复清理造成干扰。

---

## 十四、专项研究结论

截至 2026-12-18，HITL 权限规则与自定义 MCPTool 专项研究的核心验证已经完成。

已经确认：

1. PermissionRule 的主要字段和行为类型。
2. PermissionContext 的规则存储结构。
3. PermissionEngine 的默认权限检查顺序。
4. DENY、ASK、ALLOW 的优先级。
5. 规则添加和撤销后的实际权限变化。
6. 权限规则可以随 AgentState 序列化和恢复。
7. 恢复后的规则可以参与新 Agent 的实际权限判断。
8. 原始 MCPTool 对非空 `rule_content` 默认不支持具体参数匹配。
9. 自定义 MCPTool 可以实现参数级匹配。
10. 自定义 MCPTool 可以成功注册到 Toolkit。
11. 同一规则内部支持多参数 AND。
12. 多条 ALLOW 规则之间支持 OR。
13. 运行期间可以动态添加和撤销规则。
14. 自定义参数规则可以随 AgentState 恢复并继续生效。
15. 自定义参数匹配与 DENY、ASK、ALLOW 优先级可以协同工作。

本次专项到此结束。

后续如需在实际项目中使用该能力，重点关注自定义 MCPTool 对 AgentScope 内部属性的依赖，以及规则删除逻辑的版本兼容性。

**HITL 人工确认与权限规则核心功能验证完成。**