# 04. MCP 接入

> 项目版本：AgentScope 2.0.13
> MCP Python SDK：`mcp` 2.3.0（对话里 `pip` 信息打印过这个版本）
> 接入对象：高德地图远程 MCP，协议在对话里称为 Streamable HTTP
> 客户端：`MCPClient` + `HttpMCPConfig`

## 一、模块概述

本模块记录怎样把高德地图的现成 MCP 服务交给 AgentScope 2.0.13 的 Agent 调用。流式文本为什么会消失，写在 `doc/03-streaming-output.md`。这里只保留和连接、注册、权限直接相关的结论。

最后一版的关系：

```text
GAODE_API_KEY（.env.{APP_ENV}.local → config/settings.py）
   │
   ▼
MCPClient(
    name="amap_maps",
    is_stateful=False,
    mcp_config=HttpMCPConfig(
        url="https://mcp.amap.com/mcp?key=" + GAODE_API_KEY
    ),
)
   │
   ▼
Toolkit(mcps=[client])     进程内复用同一个 client 和 Toolkit
   │
   ▼
AgentState.permission_context.allow_rules
   为 maps_geo、maps_regeocode 各写一条
   PermissionRule(rule_content=None, behavior=ALLOW, source="userSettings")
   │
   ▼
Agent(..., toolkit=toolkit, state=state, react_config=ReActConfig(max_iters=10))
```

实际搭建顺序：

1. 先分清 MCP、本地 Tool、Skill。MCP 是连接外部工具的协议；Tool 执行一个操作；Skill 告诉 Agent 怎么做一类任务。
2. 用无状态 `MCPClient` 连上高德。`list_tools()` 发现 15 个工具，名字都带前缀 `mcp__amap_maps__`。
3. Key 不写进业务代码，由 `config/settings.py` 从当前环境的 dotenv 文件读出。
4. 第一次按「客户端上再找一个 call 方法」去调用失败。2.0.13 的 `MCPClient` 没有 `call_tool`。`get_tool("maps_geo")` 用的是服务端原名，返回的 `MCPTool.name` 才是带前缀的全名。
5. 注册进 Toolkit 的接口是 `add_tool()`，也可以在 `Toolkit(mcps=[client])` 里交给默认工具组。`Toolkit` 上没有 `model_post_init`。
6. Agent 第一次用地图工具时停住，最终文字是 `I'm waiting for your permission or the external execution to finish.`。流式事件里有 `RequireUserConfirmEvent`。权限上下文创建之后没有放进 `AgentState`，工具没有真正执行。
7. 放进 `AgentState` 并只允许 `maps_geo` 之后，地理编码执行成功，紧接着的 `maps_regeocode` 再次要求确认。
8. 对话里留下成功控制台的，是授权 `maps_geo` 之后的天安门查询：经纬度 `116.397463,39.909187`，并说明位于东城区。同时授权两个工具之后的那次运行，对话没有留下控制台。当前 `agents/assistant.py` 仍对 `maps_geo` 和 `maps_regeocode` 各写一条允许规则。

下面按这个顺序记录每次改动、读过的 2.0.13 源码和当时的测试输出。

## 二、实现与排查记录


## 步骤 1：MCP 在这次学习里指什么

### 目标

弄清 AgentScope 2.X / 2.0.13 里的 MCP 是什么，以及它和已有 Python 工具的差别。

### 第一版

助手的说明（后文实现都落在 2.0.13 的 `MCPClient` 上）：

- MCP 是 **Model Context Protocol（模型上下文协议）**。
- 它让 Agent 用同一套方式连接外部工具、服务和数据源，而不必为每个外部系统单独写一套调用逻辑。
- 结构是 Agent → MCP Client（连接、发现工具、调用工具）→ MCP Server（提供外部工具）。
- 地图例子：用户问北京天安门经纬度 → Agent 判断要用地图工具 → Client 向地图 MCP Server 要工具 → 得到 `maps_geo` → 传入地址 → Server 查询 → 结果回到 Agent。
- 2.X 已封装客户端。三块职责：MCP Server 提供工具，MCP Client 连接 Server，Toolkit 管理工具并交给 Agent。
- 连接方式在概述里写过 **STDIO**（本地进程、标准输入输出）和 **HTTP**（远程，概述里写支持 Streamable HTTP 和 SSE）。会话方式写过 Stateful（持久连接，要管 `connect()` / `close()`）和 Stateless（调用时建会话，调用完销毁）。2.0.13 里实际用到的对应物见步骤 2：`StdioMCPConfig` 只出现在导出列表里，没有用于高德；高德走的是 `HttpMCPConfig`。
- 和自写 Python Tool 的对比（助手原表的意思）：工具来源是外部 MCP Server；实现遵循 MCP 协议；接入是 Client 连接后再交给 Toolkit；可以本地或远程执行。
- Tool / Skill / MCP：Tool 执行一个操作；Skill 告诉 Agent 如何做一类任务；MCP 是连接外部工具的协议。三者可以一起用。

### 问题

本步没有运行失败。

### 源码

本步没有贴 2.0.13 源码。

### 解决

本步是概念，没有改代码。

### 测试源码

无。

### 测试输出

无。

### 结论

后续高德接入按「现成远程 MCP Server + Client + Toolkit + Agent」来做，不先自写 MCP Server。

---

## 步骤 2：连接高德地图 MCP

### 目标

用 2.0.13 的客户端连上高德远程 MCP，先发现工具，不接入 Agent，也不真正调用地图。

### 第一版

助手给出的、并且用户跑通的客户端是无状态 `MCPClient` + `HttpMCPConfig`。助手当时的对照表：

| 写法 | AgentScope 2.0.13 |
|---|---|
| 统一客户端 | `MCPClient` |
| HTTP 地址 | `HttpMCPConfig(url=...)` |
| 无状态 | `is_stateful=False` |

服务地址写成：

```text
https://mcp.amap.com/mcp?key=高德 Key
```

对话里把这种 HTTP 称为 **Streamable HTTP**。没有使用 SSE 专用客户端，也没有使用 `StdioMCPConfig`。选择无状态的理由（助手）：不手动维护连接生命周期，调用工具时才创建会话。

`Toolkit.__init__` 源码（步骤 7）写明：只有 **stateful 且尚未 connect** 的 client 会在构造 Toolkit 时抛错。发现工具那一次测试没有调用 `connect()`，并且成功。后面的 Toolkit / Agent 测试则调用了 `await client.connect()`，结束时 `await client.close()`。

### 问题

Key 不进聊天。配置方式在用户要求后改成由 `config/settings.py` 分发，见步骤 3。发现工具本身在改用 `MCPClient` 后成功。

### 源码

本步成功路径没有再贴客户端构造函数源码。`MCPClient` 公开方法列表里有 `close`、`connect`、`get_tool`、`is_connected`、`list_raw_tools`、`list_tools`、`set_runtime_headers`。没有 `call_tool`（步骤 5）。

### 解决

见下面的测试源码。Key 从 `config.settings.GAODE_API_KEY` 读取。异常信息里用替换把 Key 打成 `***`。

### 测试源码

```python
import asyncio

from agentscope.mcp import MCPClient, HttpMCPConfig

from config.settings import GAODE_API_KEY


async def main():
    if not GAODE_API_KEY:
        print("错误：未读取到 GAODE_API_KEY，请检查 .env 和 config/settings.py")
        return

    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    print("========== MCP 连接测试 ==========")
    print("MCP Server：高德地图")
    print("通信方式：Streamable HTTP")
    print("客户端类型：MCPClient")
    print("连接模式：Stateless")

    try:
        tools = await client.list_tools()

        print("\n========== 工具发现成功 ==========")
        print(f"发现工具数量：{len(tools)}")

        for index, tool in enumerate(tools, start=1):
            print(f"\n{index}. {tool.name}")
            print(f"   描述：{tool.description}")

    except Exception as e:
        error_message = str(e).replace(GAODE_API_KEY, "***")

        print("\nMCP 连接或工具发现失败！")
        print(f"异常类型：{type(e).__name__}")
        print(f"异常信息：{error_message}")


if __name__ == "__main__":
    asyncio.run(main())
```

### 测试输出

```text
========== MCP 连接测试 ==========
MCP Server：高德地图
通信方式：Streamable HTTP
客户端类型：MCPClient
连接模式：Stateless

========== 工具发现成功 ==========
发现工具数量：15

1. mcp__amap_maps__maps_direction_bicycling
   描述：骑行路径规划用于规划骑行通勤方案，规划时会考虑天桥、单行线、封路等情况。最大支持 500km 的骑行路线规划

2. mcp__amap_maps__maps_direction_driving
   描述：驾车路径规划 API 可以根据用户起终点经纬度坐标规划以小客车、轿车通勤出行的方案，并且返回通勤方案的数据。

3. mcp__amap_maps__maps_direction_transit_integrated
   描述：根据用户起终点经纬度坐标规划综合各类公共（火车、公交、地铁）交通方式的通勤方案，并且返回通勤方案的数据，跨城场景下必须传起点城市与终点城市

4. mcp__amap_maps__maps_direction_walking
   描述：根据输入起点终点经纬度坐标规划100km 以内的步行通勤方案，并且返回通勤方案的数据

5. mcp__amap_maps__maps_distance
   描述：测量两个经纬度坐标之间的距离,支持驾车、步行以及球面距离测量

6. mcp__amap_maps__maps_geo
   描述：将详细的结构化地址转换为经纬度坐标。支持对地标性名胜景区、建筑物名称解析为经纬度坐标

7. mcp__amap_maps__maps_regeocode
   描述：将一个高德经纬度坐标转换为行政区划地址信息

8. mcp__amap_maps__maps_ip_location
   描述：IP 定位根据用户输入的 IP 地址，定位 IP 的所在位置

9. mcp__amap_maps__maps_schema_personal_map
   描述：用于行程规划结果在高德地图展示。将行程规划位置点按照行程顺序填入lineList，返回结果为高德地图打开的URI链接，该结果不需总结，直接返回！

10. mcp__amap_maps__maps_around_search
   描述：周边搜，根据用户传入关键词以及坐标location，搜索出radius半径范围的POI

11. mcp__amap_maps__maps_search_detail
   描述：查询关键词搜或者周边搜获取到的POI ID的详细信息

12. mcp__amap_maps__maps_text_search
   描述：关键字搜索 API 根据用户输入的关键字进行 POI 搜索，并返回相关的信息

13. mcp__amap_maps__maps_schema_navi
   描述： Schema唤醒客户端-导航页面，用于根据用户输入终点信息，返回一个拼装好的客户端唤醒URI，用户点击该URI即可唤起对应的客户端APP。唤起客户端后，会自动跳转到导航页面。

14. mcp__amap_maps__maps_schema_take_taxi
   描述：根据用户输入的起点和终点信息，返回一个拼装好的客户端唤醒URI，直接唤起高德地图进行打车。直接展示生成的链接，不需要总结

15. mcp__amap_maps__maps_weather
   描述：根据城市名称或者标准adcode查询指定城市的天气
```

### 结论

2.0.13 用 `MCPClient(name="amap_maps", is_stateful=False, mcp_config=HttpMCPConfig(url=...))` 连上高德，`list_tools()` 返回 15 个工具。名称都带前缀 `mcp__amap_maps__`。助手的解释：这是 AgentScope 对 MCP 工具做命名空间之后的名字，用来区分不同 MCP 服务里的同名工具。客户端 `name` 传的是 `amap_maps`。前缀字符串是怎么拼出来的，源码没有贴出。（对话未留下可核对记录）

---

## 步骤 3：Key 不写死，经 settings 读取

### 目标

`.env` 只保存变量，`config/settings.py` 统一读取。业务代码不自己 `load_dotenv()` / `os.getenv()`。

### 第一版

对话里要求在已有 DeepSeek 配置后追加（不要覆盖 DeepSeek），并让 `.gitignore` 包含 `.env`：

```dotenv
# 高德地图 MCP
GAODE_API_KEY=你申请的高德地图_Key
```

对话里给 `settings.py` 的写法是：`load_dotenv(项目根 / ".env")`，然后

```python
# 高德地图 MCP 配置
GAODE_API_KEY = os.getenv("GAODE_API_KEY")
```

助手说明：`python-dotenv` 把 `.env` 载入环境变量；由 `settings.py` 再分发给其他模块。高德 Key 和 DeepSeek Key 是两套凭证。不要把 Key 发到聊天里。

### 问题

无失败记录。对话没有把「按 `APP_ENV` 加载 `.env.{环境}.local`」写进 MCP 步骤；那是当前文件里的写法，见本步「最终实现」。

### 源码

无 AgentScope 源码。

### 解决

测试从 `config.settings import GAODE_API_KEY`。空值时打印「未读取到 GAODE_API_KEY」并返回。

### 测试源码

见步骤 2。成功输出没有打印 Key。

### 测试输出

步骤 2 的工具发现成功，说明当时 `GAODE_API_KEY` 已被 settings 读到。具体 `.env` 文件内容没有贴出。

### 结论

对话中的分发点是 `GAODE_API_KEY = os.getenv("GAODE_API_KEY")`。URL 查询参数使用这个变量，不把 Key 写进仓库源码。

### 最终实现

`config/settings.py` 当前文件（只录和高德 Key 加载有关的部分；文件注释原文）：

```python
# 当前运行环境，默认 development
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()

# 根据当前环境加载对应配置文件
ENV_FILE = BASE_DIR / f".env.{APP_ENV}.local"

load_dotenv(ENV_FILE, override=False)

# 高德地图 MCP 配置
GAODE_API_KEY = os.getenv("GAODE_API_KEY")
```

`BASE_DIR` 是该文件的上两级目录。这里没有出现真实 Key。

---

## 步骤 4：第一次工具调用失败，以及 `get_tool` / `list_tools`

### 目标

不经过 Agent，直接调用地理编码 `maps_geo`：地址「天安门广场」，城市「北京市」。

### 第一版

第一版测试调用了 `client.call_tool("maps_geo", {"address": "天安门广场", "city": "北京市"})`。

### 问题

用户控制台：

```text
========== MCP 工具调用测试 ==========

MCP 工具调用失败！
异常类型：AttributeError
异常信息：'MCPClient' object has no attribute 'call_tool'
```

当时已确认：`MCPClient` 能创建，`list_tools()` 能列出 15 个工具。缺的是调用入口。

`dir(MCPClient)` 里和调用相关的公开方法是 `get_tool`、`list_raw_tools`、`list_tools`，没有 `call_tool`。`get_tool` 签名是 `get_tool(self, name: str) -> Any`。`list_tools` 签名是 `list_tools(self) -> list[typing.Any]`。`list_raw_tools` 签名是 `list_raw_tools(self) -> list[mcp_types._types.Tool]`。

### 源码

`agentscope/mcp/_mcp_client.py`（`Toolkit.__init__` 的类型标注写的是 `agentscope.mcp._mcp_client.MCPClient`）。用户贴出的 `MCPClient.get_tool` / `list_tools`：

```python
async def get_tool(
    self,
    name: str,
) -> MCPTool:
    """Get a tool by name from the MCP server.

    The returned MCPTool object implements ToolProtocol and can be:
    - Called directly for its final result: `await tool(arg1=val1)`
    - Streamed when `stream_progress=True`:
      `async for chunk in await tool(arg1=val1)`
    - Registered to toolkit: `toolkit.register_tool(tool)`

    Args:
        name: The name of the tool function to get.

    Returns:
        A tool object that implements ToolProtocol.

    Raises:
        ValueError: If the tool is not found.
        RuntimeError: If not connected (for stateful connections).
    """
    # Avoid circular import by importing here
    from ..tool import MCPTool

    tools = self._cached_tools
    if tools is None:
        tools = await self._discover_tools()
    target_tool = next(
        (tool for tool in tools if tool.name == name),
        None,
    )
    if target_tool is None:
        raise ValueError(
            f"Tool {name!r} not found in MCP server {self.name!r}",
        )

    # Create MCPTool based on stateful/stateless
    if not self.is_stateful:
        # Stateless: pass client generator
        return MCPTool(
            mcp_name=self.name,
            tool=target_tool,
            client_gen=self._get_client_gen,
            timeout=self.execution_timeout,
            stream_progress=self.stream_progress,
            trust_annotations=self.trust_annotations,
        )
    else:
        # Stateful: pass session
        self._validate_connection()
        return MCPTool(
            mcp_name=self.name,
            tool=target_tool,
            session=self._client,
            timeout=self.execution_timeout,
            stream_progress=self.stream_progress,
            trust_annotations=self.trust_annotations,
        )


async def list_tools(self) -> list[ToolBase]:
    """List available tools from the MCP server as wrapped
    :class:`ToolBase` instances. If `enable_tools` and `disable_tools`
    are not `None` in the constructor, the returned tools will be
    filtered accordingly.

    Returns:
        `list[ToolBase]`:
            List of available MCP tools.

    Raises:
        RuntimeError: If not connected (for stateful connections).
    """
    raw_tools = await self.list_raw_tools()
    return [await self.get_tool(_.name) for _ in raw_tools]
```

助手据此归纳的调用方式：

1. `get_tool()` 从 MCP Server 取指定工具，返回 `MCPTool`。
2. `MCPTool` 遵循 `ToolProtocol`。
3. `await tool(...)` 执行并取结果。

文档字符串里的 `toolkit.register_tool(tool)` 和 2.0.13 的 `Toolkit` 不一致，见步骤 6。

`get_tool` 在缓存的原始工具上用 `tool.name == name` 查找。`list_tools()` 先 `list_raw_tools()`，再对每个原始名 `get_tool`。因此 **Client 上用服务端原名 `maps_geo` 获取**；取回来的 `MCPTool.name` 才是带前缀的名字。助手原话：直接通过 MCP Client 调用时用服务端原始工具名 `maps_geo`；`mcp__amap_maps__maps_geo` 是交给工具系统用的完整名称。无状态分支把 `client_gen=self._get_client_gen` 传给 `MCPTool`；有状态分支要求已连接，并传入 `session=self._client`。两边都传入 `timeout`、`stream_progress`、`trust_annotations`。这些 flag 的赋值源码没有再往下贴。（对话未留下可核对记录）

### 解决

改成 `tool = await client.get_tool("maps_geo")`，再 `await tool(address=..., city=...)`。

### 测试源码

```python
import asyncio

from agentscope.mcp import MCPClient, HttpMCPConfig

from config.settings import GAODE_API_KEY


async def main():
    if not GAODE_API_KEY:
        print("错误：未读取到 GAODE_API_KEY")
        return

    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    print("========== MCP 工具调用测试 ==========")

    try:
        tool = await client.get_tool("maps_geo")

        print("工具获取成功！")
        print(f"工具名称：{tool.name}")

        result = await tool(
            address="天安门广场",
            city="北京市",
        )

        print("\n========== 工具调用成功 ==========")
        print("查询地址：天安门广场")
        print("查询城市：北京市")

        print("\n========== 返回结果 ==========")
        print(result)

    except Exception as e:
        error_message = str(e).replace(GAODE_API_KEY, "***")

        print("\nMCP 工具调用失败！")
        print(f"异常类型：{type(e).__name__}")
        print(f"异常信息：{error_message}")


if __name__ == "__main__":
    asyncio.run(main())
```

### 测试输出

```text
========== MCP 工具调用测试 ==========
工具获取成功！
工具名称：mcp__amap_maps__maps_geo

========== 工具调用成功 ==========
查询地址：天安门广场
查询城市：北京市

========== 返回结果 ==========
content=[TextBlock(type='text', text='{"results":[{"country":"中国","province":"北京市","city":"北京市","citycode":"010","district":"东城区","street":[],"number":[],"adcode":"110101","location":"116.397755,39.903182","level":"兴趣点"}]}', continues_text=False, id='4d7932df231b4df38f20161d213fbd19', created_at='2026-12-17T14:08:28.131041', finished_at=None)] state=<ToolResultState.RUNNING: 'running'> is_last=True metadata={} id='fdce5484e1a9419d9025ba8307d15530'
```

助手从中抽出的 JSON 字段：国家中国，省北京市，城市北京市，区东城区，`adcode` `110101`，`location` `116.397755,39.903182`，`level` 兴趣点。助手说明：高德 `location` 是「经度,纬度」。

同一条结果里 `state=<ToolResultState.RUNNING: 'running'>` 且 `is_last=True`。助手的解释：`state` 是工具执行状态信息，`is_last` 表示当前内容是不是最后一个响应片段；这次已经拿到结果，不要只凭 `RUNNING` 判断调用失败。助手还说返回的是 `ToolResponse`，其中有 `content`、`state`、`is_last`。

### 结论

2.0.13 不在 `MCPClient` 上提供 `call_tool`。路径是 `list_tools()` 发现、`get_tool("maps_geo")` 取得 `MCPTool`、`await tool(...)` 执行。直接调用不经过 Agent 权限，这一步成功。

---

## 步骤 5：把 MCP 放进 Toolkit

### 目标

让 Toolkit 识别高德的工具，并能取出 `mcp__amap_maps__maps_geo` 再执行。先不创建 Agent。

### 第一版

`MCPClient.get_tool` 的文档字符串写了 `toolkit.register_tool(tool)`。用户检查 `Toolkit` 的公开方法是：

```text
add_tool
call_tool
check_tool_available
clear
get_skill_instructions
get_tool
get_tool_schemas
remove_tool
```

`Toolkit.register_tool` 抛出 `AttributeError: type object 'Toolkit' has no attribute 'register_tool'`。

### 问题

注册 API 是 `add_tool`，不是 `register_tool`。接着检查 `model_post_init` 时：`AttributeError: type object 'Toolkit' has no attribute 'model_post_init'`。`MCPClient` 的 `dir()` 里有 `model_post_init`，签名打印为 `model_post_init(self, _MCPClient__context: Any) -> None`，源码没有贴出。（对话未留下可核对记录）

### 源码

`agentscope/tool/_toolkit.py`，`Toolkit.add_tool`（用户贴出的全文）：

```python
async def add_tool(
    self,
    tool: ToolBase | list[ToolBase],
    group_name: str = "basic",
) -> None:
    """Add tool to the toolkit on-the-fly.

    Args:
        tool (`ToolBase | list[ToolBase]`):
            The tool to be added.
        group_name (`str`):
            The group name of the tool to be added.
    """

    new_tools = tool if isinstance(tool, list) else [tool]

    for group in self.tool_groups:
        if group.name == group_name:
            existing_tools = {_.name for _ in group.tools}
            for new_tool in new_tools:
                if new_tool.name in existing_tools:
                    logger.warning(
                        "Duplicate tool name '%s' found in group '%s', "
                        "overwriting it.",
                        new_tool.name,
                        group.name,
                    )
                    # override the existing tool
                    group.tools = [
                        t for t in group.tools if t.name != new_tool.name
                    ] + [new_tool]
                else:
                    group.tools.append(new_tool)
                    existing_tools.add(new_tool.name)

            return

    raise ValueError(
        f"Cannot find group '{group_name}' in toolkit, only "
        f"{[_.name for _ in self.tool_groups]} are available.",
    )
```

助手强调：`add_tool` 是异步的，必须 `await`。它只往 **已经存在** 的 `group_name`（默认 `"basic"`）里加；找不到组就 `ValueError`。同名则警告并覆盖。

同一文件 `Toolkit.__init__`（用户贴出的全文）：

```python
def __init__(
    self,
    tools: list[ToolBase] | None = None,
    skills_or_loaders: Sequence[str | Skill | SkillLoaderBase]
    | None = None,
    mcps: list[MCPClient] | None = None,
    tool_groups: list[ToolGroup] | None = None,
    meta_tool_response_template: str = DEFAULT_META_TOOL_RESPONSE_TEMPLATE,
    skill_instruction_template: str = DEFAULT_SKILL_INSTRUCTION,
) -> None:
    """Initialize the toolkit.

    Args:
        tools (`list[ToolBase] | None`, optional):
            The tool objects that belong to the "basic" tool group.
        skills_or_loaders (`list[str | Skill | SkillLoaderBase] | None`, \
        optional):
            The agent skill directories to be registered in the "basic"
            tool group.
        mcps (`list[MCPClient] | None`, optional):
            The mcp clients to be registered in the "basic" tool group.
        tool_groups (`list[ToolGroup] | None`, optional):
            The tool groups to be registered.
        ...
    """

    if tool_groups is not None and any(
        _.name == "basic" for _ in tool_groups
    ):
        raise ValueError(
            "The 'basic' tool group is reserved for the default tool "
            "group. Don't include 'basic' in the tool_groups argument "
            "when you also provide tools, skills or mcps in the "
            "constructor.",
        )

    self.tool_groups = [
        ToolGroup(
            name="basic",
            tools=tools or [],
            skills_or_loaders=skills_or_loaders or [],
            mcps=mcps or [],
        ),
    ] + (tool_groups or [])

    if len(set(_.name for _ in self.tool_groups)) != len(
        self.tool_groups,
    ):
        raise ValueError(
            "Tool groups must not contain duplicate tool groups.",
        )

    # The stateful MCP clients should be initialized already
    for group in self.tool_groups:
        for client in group.mcps:
            if client.is_stateful and not client.is_connected:
                raise ValueError(
                    f"The MCP client '{client.name}' is stateful, but "
                    f"not connected.",
                )

    self.meta_tool_response_template = meta_tool_response_template
    self.skill_instruction_template = skill_instruction_template

    self.builtin_meta_tool = RegisteredTool(
        tool=ResetTools(
            groups=self.tool_groups,
            response_template=meta_tool_response_template,
        ),
    )

    self.builtin_skill_viewer = RegisteredTool(
        tool=SkillViewer(
            get_skills_method=self._get_available_skills,
        ),
    )
```

`__init__` 的文档字符串写明：`mcps` 是要注册进 `"basic"` 工具组的 MCP client。构造时并不调用 `list_tools()`。

`agentscope/tool/_tool_group.py`，`ToolGroup.__init__` 里和 MCP 有关的部分（用户贴出）：

```python
def __init__(
    self,
    name: Literal["basic"] | str,
    description: str | None = None,
    instructions: str | None = None,
    tools: list[ToolBase] | None = None,
    skills_or_loaders: Sequence[str | Skill | SkillLoaderBase]
    | None = None,
    mcps: list[MCPClient] | None = None,
) -> None:
    """Initialize the tool group.
    ...
        mcps (`list[MCPClient] | None`, optional):
            The mcps in this group.
    """
    ...
    # Copy the caller's lists: add_tool() appends to them in place, so
    # keeping the reference would mutate the caller's data.
    self.tools = list(tools or [])
    self.mcps = list(mcps or [])
```

非 `basic` 组必须有 `description`。`basic` 可以没有。`ToolGroup` 公开方法列表里只有 `list_skills`，没有在初始化时拉 MCP 工具。

`Toolkit.get_tool_schemas` / `Toolkit.get_tool` 都走 `_get_available_tools`。`get_tool_schemas` 对每个可用工具 `tool.get_tool_schema()`。`get_tool` 按名字取 `RegisteredTool`，返回 `registered_tool.tool`，没有则 `None`。两者都是异步的。

`agentscope/tool/_toolkit.py`，`Toolkit._get_available_tools`（用户贴出的全文）：

```python
async def _get_available_tools(
    self,
    groups: list[str] | None,
) -> dict[str, RegisteredTool]:
    """Return the currently available tools based on the given
    activated tool groups. Tools in the ``"basic"`` group are always
    included. When at least one tool group is registered, the built-in
    meta tool is also included.

    .. note:: Each MCP client's tools are sorted by name. Tool group,
     Python tool and MCP client order is preserved.
    ...
    """
    available_tools = {}

    skills = await self._get_available_skills(groups)
    if len(skills):
        available_tools[
            self.builtin_skill_viewer.tool.name
        ] = self.builtin_skill_viewer

    if (
        len(self.tool_groups) == 1
        and self.tool_groups[0].name != "basic"
        or len(self.tool_groups) > 1
    ):
        available_tools[
            self.builtin_meta_tool.tool.name
        ] = self.builtin_meta_tool

    groups_filter = ["basic"] + (groups or [])
    for group in self.tool_groups:
        if group.name not in groups_filter:
            continue

        cache_tools = []
        for tool in group.tools:
            cache_tools.append(tool)

        for client in group.mcps:
            try:
                cache_tools.extend(
                    sorted(
                        await client.list_tools(),
                        key=lambda tool: tool.name,
                    ),
                )
            except Exception as e:
                logger.warning(
                    "Skipping MCP '%s' in group '%s': listing its "
                    "tools failed with %s",
                    client.name,
                    group.name,
                    _describe_exception(e),
                )

        for tool in cache_tools:
            if tool.name in available_tools:
                logger.warning(
                    "Duplicate tool name '%s' found in group '%s', "
                    "overwriting it.",
                    tool.name,
                    group.name,
                )
            available_tools[tool.name] = RegisteredTool(
                tool=tool,
                group=group.name,
            )

    return available_tools
```

助手根据这段源码说的三点：MCP 同名时后加入的覆盖先前的并警告；某个 MCP Server 列工具失败时跳过该 client，不让整个列表失败；每个 client 的工具按名称排序，工具组和 client 的顺序保留。`"basic"` 组始终包含。只有一组且组名不是 `basic`，或多于一组时，才放入内置 meta tool。

`Toolkit.call_tool` 也先 `await self._get_available_tools(state.tool_context.activated_groups)`。它的文档字符串：按增量产出 `ToolChunk`，最后产出完整 `ToolResponse`；累积发生在这个函数里。签名是 `(self, tool_call: ToolCallBlock, state: AgentState)`。这是 Toolkit 的执行入口，不是 `MCPClient.call_tool`。

### 解决

实际采用的是构造参数，不是循环 `add_tool`：

```python
toolkit = Toolkit(mcps=[client])
```

助手的理由：`mcps` 会放进默认 `basic` 组；真正列工具发生在 `get_tool_schemas()` / `get_tool()` → `_get_available_tools()` → `client.list_tools()`。`add_tool` 循环没有形成一次跑通的测试输出。（对话未留下可核对记录）

### 测试源码

对话里写过的集成测试（连接、`Toolkit(mcps=[client])`、`get_tool_schemas()`、按前缀名取工具、再调用、`finally` 里 `close`）：

```python
import asyncio
import json

from agentscope.mcp import MCPClient, HttpMCPConfig
from agentscope.tool import Toolkit

from config.settings import GAODE_API_KEY


async def main():
    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    try:
        await client.connect()
        print("========== MCP Server 连接成功 ==========")

        toolkit = Toolkit(mcps=[client])
        print("Toolkit 创建成功！")

        schemas = await toolkit.get_tool_schemas()

        print("\n========== Toolkit 工具列表 ==========")
        for schema in schemas:
            function = schema.get("function", {})
            print("工具名称：", function.get("name"))
            print("工具描述：", function.get("description"))

        tool_name = "mcp__amap_maps__maps_geo"
        tool = await toolkit.get_tool(tool_name)

        if tool is None:
            print(f"\n未找到工具：{tool_name}")
            return

        print(f"\n成功获取工具：{tool.name}")

        print("\n========== 调用高德地图工具 ==========")

        result = await tool(
            address="天安门广场",
            city="北京市",
        )

        print("调用结果：")
        for item in result.content:
            if hasattr(item, "text"):
                print(item.text)
            else:
                print(item)

    finally:
        await client.close()
        print("\nMCP Client 已关闭")


if __name__ == "__main__":
    asyncio.run(main())
```

注意：这里 `toolkit.get_tool` 用的是前缀名 `mcp__amap_maps__maps_geo`。`client.get_tool` 用的是 `maps_geo`。

### 测试输出

（对话未留下可核对记录）。用户下一条只说「下一步」，对话记录里没有这段测试的控制台。助手下一条把这次 Toolkit 集成说成已经通过，但没有附上输出，不能当作实测记录。

后面 Agent 测试打印过「高德 MCP 连接成功！」「Toolkit 创建成功！」，那是 Agent 测试自己的打印，不是上面这份 schema 列表。

### 结论

2.0.13 把 MCP client 交给 `Toolkit(mcps=[...])`，放在 `ToolGroup.mcps`。可用工具在 `_get_available_tools` 里通过 `client.list_tools()` 现拉，并按 `MCPTool.name`（带 `mcp__amap_maps__` 前缀）放进字典。`register_tool` 不存在。`add_tool` 存在且是异步的，用于往已有组追加 `ToolBase`。`Toolkit` 没有 `model_post_init`。

---

## 步骤 6：Agent 停在权限确认

### 目标

把 `Toolkit(mcps=[client])` 交给 Agent，让模型自己决定调用高德，而不是测试代码里写死 `maps_geo`。

### 第一版

测试创建无状态 client，`connect()`，`Toolkit(mcps=[client])`，`create_model()`，`Agent(..., toolkit=toolkit, react_config=ReActConfig(max_iters=10))`，`await agent.reply(user_msg)`。系统提示要求：问地点时优先用高德工具，按工具结果回答，不要编造经纬度，没有结果就说明，用中文。用户问题：「请查询天安门广场的经纬度、所属行政区，并告诉我查询结果。」`finally` 里 `await client.close()`。

`ReActConfig` 的类源码没有成功贴出。对话里只用了 `ReActConfig(max_iters=10)`。（对话未留下可核对记录）

`Agent.__init__` 文档片段（行号是当时 `inspect` 切片的行号）：

```text
toolkit (`Toolkit | None`, optional):
    The toolkit used for registering tools, MCPs and skills as the
    sole source.
state (`AgentState | None`, optional):
    The agent state. A new state will be created if not provided.
```

以及：

```python
# The permission engine
self._engine = PermissionEngine(self.state.permission_context)
...
self.toolkit = toolkit or Toolkit()
```

也就是：没传 `state` 会新建一份；权限引擎用的是 `self.state.permission_context`。

### 问题

用户控制台：

```text
高德 MCP 连接成功！
Toolkit 创建成功！
DeepSeek 模型创建成功！
Agent 创建成功！

========== 用户问题 ==========
[TextBlock(type='text', text='请查询天安门广场的经纬度、所属行政区，并告诉我查询结果。', continues_text=False, id='98dd6f7d3a60466b943c8b807e54bed5', created_at='2026-12-17T14:20:18.367942', finished_at=None)]

========== Agent 开始处理 ==========

========== Agent 最终回答 ==========
[TextBlock(type='text', text="I'm waiting for your permission or the external execution to finish.", continues_text=False, id='c1b5723bb66647d2aad5a237b1ed9610', created_at='2026-12-17T14:20:20.976315', finished_at=None)]

MCP Client 已关闭！
```

助手判断：这不是高德错误，也不是 Key 无效。`Agent.reply` 会消费流，但只把 `Msg` 留下来。等待文案这句字符串的生成位置，源码没有贴出。（对话未留下可核对记录）

`agentscope.agent.Agent.reply`（用户贴出的实现）：

```python
async def reply(
    self,
    inputs: Msg
    | list[Msg]
    | UserConfirmResultEvent
    | UserInterruptEvent
    | ExternalExecutionResultEvent
    | None = None,
    structured_schema: Type[BaseModel] | None = None,
) -> Msg:
    """Reply to the given inputs, consuming all streamed events.
    ...
            - a `UserConfirmResultEvent` or
              `ExternalExecutionResultEvent` to continue from the
              outside interaction required by the previous reply,
    ...
    """
    final_msg: Msg | None = None
    async for evt_or_msg in self._reply(
        inputs=inputs,
        structured_schema=structured_schema,
    ):
        if isinstance(evt_or_msg, Msg):
            final_msg = evt_or_msg
    if final_msg is None:
        raise RuntimeError("Agent did not produce a final message.")
    return final_msg
```

`reply_stream` 的文档写明它可以产出 `RequireUserConfirmEvent` 和 `RequireExternalExecutionEvent` 等；`yield_final_msg=False` 时会跳过 `Msg`。事件类型细节详见流式输出排查。

### 源码

`agentscope.agent.Agent._execute_tool_call` 里权限三段（用户贴出）：

```python
decision = await self._check_permission(
    tool_call,
    tool,
    parsed_input,
)

if decision.behavior in [
    PermissionBehavior.ASK,
    PermissionBehavior.PASSTHROUGH,
]:
    ...
    self._update_tool_call_state(
        tool_call.id,
        ToolCallState.ASKING,
    )

    tool_call.suggested_rules = decision.suggested_rules or []
    yield RequireUserConfirmEvent(
        reply_id=self.state.reply_id,
        tool_calls=[tool_call],
    )
    return

if decision.behavior == PermissionBehavior.DENY:
    async for evt in self._handle_error_tool_call(
        tool_call,
        decision.message,
        state=ToolResultState.DENIED,
    ):
        yield evt
    return

if decision.behavior == PermissionBehavior.ALLOW:
    self._update_tool_call_state(
        tool_call.id,
        ToolCallState.ALLOWED,
    )
    yield ToolResultStartEvent(...)
    if tool.is_external_tool:
        ...
        yield RequireExternalExecutionEvent(
            reply_id=self.state.reply_id,
            tool_calls=[tool_call],
        )
        return
    async for chunk in self._acting(tool_call):
        ...
```

助手的对照：`ASK` / `PASSTHROUGH` → `RequireUserConfirmEvent` 并返回；`DENY` → 拒绝；`ALLOW` → 执行。外部工具才会再发 `RequireExternalExecutionEvent`。

`Agent._check_permission_impl`（用户贴出）：

```python
async def _check_permission_impl(
    self,
    tool_call: ToolCallBlock,
    tool: ToolBase,
    tool_input: dict[str, Any],
) -> PermissionDecision:
    """Core permission resolution, wrapped by ``on_check_permission``.

    A call already allowed by user confirmation short-circuits to ALLOW;
    otherwise the built-in engine evaluates the tool and its input. See
    :meth:`_check_permission` for the argument and return semantics.
    """
    if tool_call.state == ToolCallState.ALLOWED:
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="Already allowed by user confirmation.",
        )
    return await self._engine.check_permission(tool, tool_input)
```

`agentscope/permission/_engine.py`，`PermissionEngine.check_permission`（用户贴出）。类在控制台打印为 `agentscope.permission._engine.PermissionEngine`。中文标题那一行有编码损坏，方法体完整：

```python
async def check_permission(
    self,
    tool: ToolBase,
    tool_input: dict[str, Any],
) -> PermissionDecision:
    """Check permission for a tool execution request.

    Dispatches to a per-mode private method so each mode's policy
    is self-contained and readable in isolation:

    - DEFAULT      → :meth:`_check_default`
    - EXPLORE      → :meth:`_check_explore`
    - ACCEPT_EDITS → :meth:`_check_accept_edits`
    - BYPASS       → :meth:`_check_bypass`
    - DONT_ASK     → :meth:`_check_dont_ask`
    ...
    """
    mode = self.context.mode
    if mode == PermissionMode.DEFAULT:
        return await self._check_default(tool, tool_input)
    if mode == PermissionMode.EXPLORE:
        return await self._check_explore(tool, tool_input)
    if mode == PermissionMode.ACCEPT_EDITS:
        return await self._check_accept_edits(tool, tool_input)
    if mode == PermissionMode.BYPASS:
        return await self._check_bypass(tool, tool_input)
    if mode == PermissionMode.DONT_ASK:
        return await self._check_dont_ask(tool, tool_input)
    raise ValueError(f"Unknown permission mode: {mode}")
```

同一文件 `_check_default` 的文档字符串（助手当作根因说明引用）：

> Every operation requires explicit permission unless it is a read-only invocation, an allow rule matches, or the tool's own `check_permissions` returns ALLOW.

评估顺序（文档字符串原文编号）：

1. Deny rules → DENY
2. Ask rules → ASK（带 suggestions）
3. Read-only fast path → ALLOW
4. `tool.check_permissions`：ALLOW / DENY 原样返回；safety ASK（bypass-immune）带 suggestions 返回，allow rules 不能覆盖；非安全 ASK / PASSTHROUGH → 继续
5. Allow rules → ALLOW
6. Default → ASK（带 suggestions）

第 6 步代码：

```python
default = PermissionDecision(
    behavior=PermissionBehavior.ASK,
    message=f"Permission required for {tool.name}",
    decision_reason=f"Mode: {self.context.mode.value}",
)
```

测试没有设置权限模式。`PermissionContext.mode` 的默认值是 `PermissionMode.DEFAULT`（步骤 7）。

`agentscope.tool._adapters.MCPTool`（控制台类路径）。`check_read_only` / `check_permissions` 用户贴出：

```python
async def check_read_only(
    self,
    tool_input: dict[str, Any],
) -> bool:
    """Decide whether this specific invocation is read-only.

    Returns the static :attr:`is_read_only` attribute by default.
    ...
    """
    return self.is_read_only


async def check_permissions(
    self,
    *_args: Any,
    **_kwargs: Any,
) -> PermissionDecision:
    """Check permissions for the MCP tool usage.

    Default implementation allows all operations.

    Returns:
        `PermissionDecision`:
            Permission decision (default: ask for confirmation).
    """
    if self.is_read_only:
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="This is a read-only MCP tool. Allowing execution.",
        )
    return PermissionDecision(
        behavior=PermissionBehavior.ASK,
        message="MCP tools must be explicitly allowed by the user.",
    )
```

文档字符串写 “allows all operations”，函数体在 `is_read_only` 为假时返回 `ASK`。助手采用的是函数体：`is_read_only=True` → `ALLOW`；`is_read_only=False` → `ASK`，消息是 “MCP tools must be explicitly allowed by the user.”

高德实例的实测（测试源码按这个顺序打印：工具名、类型、`is_read_only`、`is_external_tool`、`is_mcp`、`check_read_only(...)`、`check_permissions({}).behavior`、`.message`）。控制台中文标签损坏，可恢复的值是：

```text
mcp__amap_maps__maps_geo
<class 'agentscope.tool._adapters.MCPTool'>
is_read_only? False
is_external_tool? False
is_mcp? True
check_read_only? False
behavior? PermissionBehavior.ASK
message? MCP tools must be explicitly allowed by the user.
```

这次取值用的是 `await toolkit.get_tool("mcp__amap_maps__maps_geo")`，`check_read_only` 的输入是 `{"address": "天安门广场", "city": "北京市"}`，`check_permissions` 的输入是 `{}`。

助手的解释：`is_mcp=True` 表示这是 MCP 工具；`is_external_tool=False` 表示它不是要外部执行器代跑的工具，**不等于**不需要权限确认，两套机制独立；`is_read_only=False` 所以没有只读快速放行，`check_permissions()` 返回 `ASK`。

### 解决

本步只定位原因，还没有改权限。见步骤 7。

### 测试源码

实例属性那段（Key 仍来自 settings，URL 与前面相同）：

```python
await client.connect()
toolkit = Toolkit(mcps=[client])
tool = await toolkit.get_tool("mcp__amap_maps__maps_geo")
print("工具名称：", tool.name)
print("工具类型：", type(tool))
print("is_read_only：", tool.is_read_only)
print("is_external_tool：", tool.is_external_tool)
print("is_mcp：", tool.is_mcp)
result = await tool.check_read_only({
    "address": "天安门广场",
    "city": "北京市",
})
print("check_read_only：", result)
decision = await tool.check_permissions({})
print("behavior：", decision.behavior)
print("message：", decision.message)
```

### 测试输出

见上面的等待消息，以及编码损坏但值可恢复的 flag 输出。

### 结论

Agent 停住是因为 DEFAULT 模式下，`maps_geo` 的 `MCPTool` 不是只读，`check_permissions` 返回非安全 `ASK`，又没有 allow rule，于是 `_execute_tool_call` 发出 `RequireUserConfirmEvent`。`reply()` 只把最后的 `Msg` 交出来，文本是等待权限或外部执行结束。`is_external_tool` 为 `False`，所以这条路径不是外部执行。流式事件怎么分类，详见流式输出排查。

---

## 步骤 7：用 allow rule 自动允许指定地图工具

### 目标

只自动允许需要的 MCP 工具，不改 `MCPTool`，也不把模式改成 `BYPASS`。其他工具仍走原来的权限检查。

### 第一版

无规则的 `PermissionContext()` / 默认 `AgentState()`。`allow_rules`、`deny_rules`、`ask_rules` 默认都是空字典。

### 问题

空规则下走到 `_check_default` 第 6 步，`ASK`。

### 源码

`agentscope/permission/_context.py`，`PermissionContext`（用户贴出的类体；前面的中文标题行编码损坏）：

```python
class PermissionContext(BaseModel):
    """Context for permission checking.

    Contains the permission mode, working directories, and all configured
    permission rules organized by behavior type (allow, deny, ask).
    """

    mode: PermissionMode = PermissionMode.DEFAULT
    """The current permission mode."""

    working_directories: dict[str, AdditionalWorkingDirectory] = Field(
        default_factory=dict,
    )
    """Additional directories allowed for file operations, keyed by path."""

    allow_rules: dict[str, list[PermissionRule]] = Field(default_factory=dict)
    """Rules that allow tool execution, keyed by tool name."""

    deny_rules: dict[str, list[PermissionRule]] = Field(default_factory=dict)
    """Rules that deny tool execution, keyed by tool name."""

    ask_rules: dict[str, list[PermissionRule]] = Field(default_factory=dict)
    """Rules that require user confirmation, keyed by tool name."""
```

构造签名里 `mode` 默认 `PermissionMode.DEFAULT`。助手的表：`allow_rules` 命中则允许，`deny_rules` 命中则拒绝，`ask_rules` 命中则要求确认。key 是工具名。

`agentscope/permission/_rule.py`，`PermissionRule`：

```python
class PermissionRule(BaseModel):
    """Permission rule for tool usage.

    A permission rule defines whether a specific tool or tool operation
    should be allowed, denied, or require user confirmation. The
    rule_content field has different semantics depending on the tool_name:

    - For "Bash": rule_content is a substring pattern matched against the
      command Example: rule_content="npm install" matches "npm install express"

    - For "Write"/"Read": rule_content is a glob pattern matched against file
      paths Example: rule_content="src/**" matches "src/main.py"

    - For other tools: rule_content is a tool-specific filter pattern
    """

    tool_name: str
    rule_content: str | None
    """Optional filter pattern - semantics depend on tool_name."""

    behavior: PermissionBehavior
    """The permission behavior ("allow", "deny", or "ask")."""

    source: str
    """Where this rule originated from (e.g., "userSettings",
    "projectSettings")."""
```

`agentscope/state/_state.py`，`AgentState.permission_context`：

```python
permission_context: PermissionContext = Field(
    default_factory=PermissionContext,
)
"""The permission context that will be passed to the toolkit to determine
the tool permissions."""
```

不传入时用默认 `PermissionContext`。Agent 构造时 `PermissionEngine(self.state.permission_context)`。

`agentscope/permission/_engine.py`，`_check_allow_rules`（同一次输出里中文标题有损坏，函数体完整）：

```python
async def _check_allow_rules(
    self,
    tool: ToolBase,
    input_data: dict[str, Any],
) -> PermissionDecision | None:
    """Check if any allow rules match the request.
    ...
        ALLOW decision if a rule matches, None otherwise
    """
    rules = self.context.allow_rules.get(tool.name, [])
    inputs = tool.get_permission_inputs(input_data)
    if not inputs:
        return None
    for operation in inputs:
        for rule in rules:
            if await self._rule_matches(tool, rule, operation):
                break
        else:
            return None
    return PermissionDecision(
        behavior=PermissionBehavior.ALLOW,
        message=f"Permission granted for {tool.name}",
        updated_input=input_data,
    )
```

`_rule_matches` 开头：

```python
# Empty rule_content matches everything
if not rule.rule_content:
    return True
```

助手的解释：`rule_content` 是 `None` 或空字符串时，规则匹配全部输入，不必为地址、城市写过滤条件。Bash / 文件工具的匹配语义不能直接套到 MCP 上。

`MCPTool.get_permission_inputs`：

```python
def get_permission_inputs(
    self,
    tool_input: dict[str, Any],
) -> list[dict[str, Any]]:
    """Return the inputs that must each be covered by permission rules.

    Compound tools may split an invocation into individual operations.
    Deny and ask rules apply when any operation matches; allow rules
    must cover every operation. Safety checks still receive the
    original input. The returned list must not be empty.
    """
    return [tool_input]
```

助手的解释：MCP 工具不把一次调用拆成多个操作；allow 规则要覆盖每一个权限输入；这里只有一个输入，所以一条匹配的 allow rule 就能放行。规则字典的 key 用工具名。实测名是 `mcp__amap_maps__maps_geo`，不是 `maps_geo`。`_restriction_rules` 用 `rules.get(tool.name, [])`，若工具有 `_legacy_restriction_name` 再合并旧名。

因为 `check_permissions` 返回的是非安全 `ASK`，`_check_default` 不会在第 4 步返回，而会继续到第 5 步 allow rules。助手结论：不必改 `MCPTool`，也不必 `BYPASS`。

### 解决

对话里验证通过的配置：

```python
geo_tool = await client.get_tool("maps_geo")

permission_context = PermissionContext(
    allow_rules={
        geo_tool.name: [
            PermissionRule(
                tool_name=geo_tool.name,
                rule_content=None,
                behavior=PermissionBehavior.ALLOW,
                source="userSettings",
            )
        ]
    }
)

agent_state = AgentState(
    permission_context=permission_context,
)

agent = Agent(
    name="地图助手",
    system_prompt=system_prompt,
    model=model,
    toolkit=toolkit,
    state=agent_state,
    react_config=ReActConfig(max_iters=10),
)
```

`geo_tool.name` 实际是 `mcp__amap_maps__maps_geo`。`client.get_tool` 的参数仍是服务端原名 `"maps_geo"`。只授权这一个工具。

后来同一次任务里模型又调用了 `maps_regeocode`，该名字不在 `allow_rules` 里，于是再次 `RequireUserConfirmEvent`。助手提出的最小扩展是再授权 `maps_regeocode`，`rule_content=None`，`behavior=ALLOW`，`source="userSettings"`，key 用 `regeocode_tool.name`。对话在写出这段修改后结束，没有下一次运行输出。（对话未留下可核对记录）

当前仓库里的写法不是新建一份只含地图规则的 `PermissionContext`，而是在已有 `state.permission_context.allow_rules` 上写入这两个工具。见步骤 9。

### 测试源码

第一次被助手标成通过的 Agent 测试，是在原来的 `reply()` 测试上加入上面的 `permission_context` / `AgentState`。流式那次的完整测试源码见步骤 8。对比 `reply` 与 `reply_stream` 时，有一版 `create_agent` 写成了 `state=AgentState()`，把已经建好的 `permission_context` 丢掉了。助手指出这和源码一致：引擎只用传入的 `state`。修复是 `AgentState(permission_context=permission_context)`。那次失败输出见步骤 8，不单列成成功。

### 测试输出

见步骤 8 的两次成功输出。单独的「授权前 / 授权后 PermissionDecision」测试输出没有出现在对话记录里。（对话未留下可核对记录）

### 结论

DEFAULT 下，对 `mcp__amap_maps__maps_geo` 放一条 `rule_content=None` 的 `PermissionRule(behavior=ALLOW, source="userSettings")`，经 `AgentState.permission_context` 交给 `PermissionEngine`，这个工具可以不再弹出确认。规则按 **带前缀的工具名** 匹配，一次任务里的每个工具各自检查。

---

## 步骤 8：Agent 使用 `maps_geo` 的实测

### 目标

确认 Agent 自己选出高德工具、权限放行、拿到地理结果并写成回答。

### 第一版

无 allow rule 的 `reply()`，结果是等待句，见步骤 6。

### 问题

两处和「规则没有交到 Agent」或「第二个工具没授权」有关的失败，输出如下。流式事件名只作为当时计数保留，分类详见流式输出排查。

失败 A：对比测试里 `create_agent` 使用了空的 `AgentState()`。非流式最终回答仍是 `I'm waiting for your permission or the external execution to finish.` 流式侧出现一次工具调用，名称 `mcp__amap_maps__maps_geo`，事件计数里 `RequireUserConfirmEvent: 1`，最终回答同样是等待句。没有工具结果。

失败 B：把 `permission_context` 传进 `AgentState` 之后，流式过程是：

```text
我来查询天安门广场的地理信息。

[工具调用]
工具名称: mcp__amap_maps__maps_geo

[工具执行开始]
工具名称: mcp__amap_maps__maps_geo

[工具结果] {"results":[{"country":"中国","province":"北京市","city":"北京市","citycode":"010","district":"东城区","street":[],"number":[],"adcode":"110101","location":"116.397755,39.903182","level":"兴趣点"}]}

[工具执行结束]
执行状态: success
我再用经纬度反查一次，以核对所属行政区信息。

[工具调用]
工具名称: mcp__amap_maps__maps_regeocode
```

随后最终回答仍是等待句。事件计数：`ToolCallStartEvent: 2`，`ToolResultStartEvent: 1`，`ToolResultTextDeltaEvent: 1`，`ToolResultEndEvent: 1`，`RequireUserConfirmEvent: 1`。助手的解释：第一次 `maps_geo` 已执行成功；第二次 `maps_regeocode` 没有授权，所以确认事件出现，任务没有完成。非流式 `reply()` 的最终 `Msg` 也是等待句；这次输出没有打印非流式停在哪个工具名。（对话未留下可核对记录）

助手同时写过一条提示，希望地点查询优先 `maps_geo`，若已经返回经纬度和行政区就不要再调 `maps_regeocode`。并说明提示只是引导。双工具授权后的再跑结果（对话未留下可核对记录）。

### 源码

见步骤 6、7。

### 解决

成功路径只预授权 `maps_geo`，并且 `Agent(state=AgentState(permission_context=...))`。

### 测试源码

非流式成功那次没有在对话记录里再贴完整文件，结构就是步骤 7 的权限代码加上步骤 6 的 `agent.reply(user_msg)`。

被助手标成通过的流式测试源码（事件分支只保留到能看出工具名、参数、结果和确认；其余事件对象字段详见流式输出排查）：

```python
geo_tool = await client.get_tool("maps_geo")

permission_context = PermissionContext(
    allow_rules={
        geo_tool.name: [
            PermissionRule(
                tool_name=geo_tool.name,
                rule_content=None,
                behavior=PermissionBehavior.ALLOW,
                source="userSettings",
            )
        ]
    }
)

agent_state = AgentState(permission_context=permission_context)

toolkit = Toolkit(mcps=[client])
model = create_model()

agent = Agent(
    name="地图助手",
    system_prompt=system_prompt,
    model=model,
    toolkit=toolkit,
    state=agent_state,
    react_config=ReActConfig(max_iters=10),
)

user_msg = Msg(
    name="user",
    role="user",
    content=[{
        "type": "text",
        "text": "请查询天安门广场的经纬度、所属行政区，并告诉我查询结果。",
    }],
)

final_msg = None
async for event in agent.reply_stream(user_msg, yield_final_msg=True):
    if isinstance(event, TextBlockDeltaEvent):
        print(event.delta, end="", flush=True)
    elif isinstance(event, ToolCallStartEvent):
        print("\n\n========== 工具调用开始 ==========")
        print("工具名称:", event.tool_call_name)
        print("调用 ID:", event.tool_call_id)
    elif isinstance(event, ToolCallDeltaEvent):
        print(event.delta, end="", flush=True)
    elif isinstance(event, ToolCallEndEvent):
        print("\n========== 工具调用请求结束 ==========")
        print("调用 ID:", event.tool_call_id)
    elif isinstance(event, ToolResultStartEvent):
        print("\n========== 工具执行开始 ==========")
        print("工具名称:", event.tool_call_name)
        print("调用 ID:", event.tool_call_id)
    elif isinstance(event, ToolResultTextDeltaEvent):
        print("\n[工具结果增量]", event.delta, end="", flush=True)
    elif isinstance(event, ToolResultEndEvent):
        print("\n========== 工具执行结束 ==========")
        print("调用 ID:", event.tool_call_id)
        print("执行状态:", event.state)
    elif isinstance(event, RequireUserConfirmEvent):
        print("\n========== 需要用户确认 ==========")
        for tool_call in event.tool_calls:
            print("工具名称:", tool_call.name)
            print("工具参数:", tool_call.input)
    elif isinstance(event, Msg):
        final_msg = event
```

client 的创建、`connect()`、`finally: await client.close()` 与步骤 2 相同。这次 `reply_stream` 没有传 `structured_schema`。

### 测试输出

非流式，只授权 `maps_geo`：

```text
高德 MCP 连接成功！
MCP 工具权限配置完成！
已授权工具: mcp__amap_maps__maps_geo
Toolkit 创建成功！
DeepSeek 模型创建成功！
Agent 创建成功！

========== 用户问题 ==========
[TextBlock(type='text', text='请查询天安门广场的经纬度、所属行政区，并告诉我查询结果。', continues_text=False, id='b31c33e56e17408b8f1540dc3048728b', created_at='2026-12-17T14:49:10.314658', finished_at=None)]

========== Agent 开始处理 ==========

========== Agent 最终回答 ==========
[TextBlock(type='text', text='根据高德地图查询结果，天安门广场的地理信息如下：\n\n- **经纬度**：116.397755, 39.903182（经度 116.397755，纬度 39.903182）\n- **所属行政区**：中国 北京市 北京市 东城区（行政区划代码 adcode：110101）\n- **匹配级别**：兴趣点（POI）\n\n查询结果显示其位于北京市东城区。', continues_text=False, id='b2eb44bf98ea4405b32991a1fb30d35b', created_at='2026-12-17T14:49:14.745799', finished_at=None)]

MCP Client 已关闭！
```

助手注明：这次没有出现等待句，也没有要求手动确认。中间没有打印工具过程，是因为 `reply()` 不把中间事件交给调用者。

流式，同一授权：

```text
高德 MCP 连接成功！
MCP 工具权限配置完成！
已授权工具: mcp__amap_maps__maps_geo
Toolkit 创建成功！
DeepSeek 模型创建成功！
Agent 创建成功！

========== 用户问题 ==========
[TextBlock(type='text', text='请查询天安门广场的经纬度、所属行政区，并告诉我查询结果。', continues_text=False, id='f8e6c1ce14c84e218c882cbb4dc5ed1e', created_at='2026-12-17T14:56:40.416523', finished_at=None)]

========== Agent 开始处理 ==========
我来查询天安门广场的地理信息。

========== 工具调用开始 ==========
工具名称: mcp__amap_maps__maps_geo
调用 ID: call_00_Vaxhtp7hQ9uN9Twxba8t2267
{"address": "天安门广场", "city": "北京市"}
========== 工具调用请求结束 ==========
调用 ID: call_00_Vaxhtp7hQ9uN9Twxba8t2267

========== 工具执行开始 ==========
工具名称: mcp__amap_maps__maps_geo
调用 ID: call_00_Vaxhtp7hQ9uN9Twxba8t2267

[工具结果增量] {"results":[{"country":"中国","province":"北京市","city":"北京市","citycode":"010","district":"东城区","street":[],"number":[],"adcode":"110101","location":"116.397755,39.903182","level":"兴趣点"}]}
========== 工具执行结束 ==========
调用 ID: call_00_Vaxhtp7hQ9uN9Twxba8t2267
执行状态: success
根据高德地图的查询结果，天安门广场的信息如下：

- **经纬度**：东经 116.397755，北纬 39.903182
- **所属行政区**：北京市东城区（行政区划代码 110101）
- **所属省/市**：中国 北京市
- **匹配级别**：兴趣点（POI）
========== Agent 回复结束 ==========
结束原因: completed


========== Agent 最终回答 ==========
[TextBlock(type='text', text='根据高德地图的查询结果，天安门广场的信息如下：\n\n- **经纬度**：东经 116.397755，北纬 39.903182\n- **所属行政区**：北京市东城区（行政区划代码 110101）\n- **所属省/市**：中国 北京市\n- **匹配级别**：兴趣点（POI）', continues_text=False, id='3381022acea640cdb1c86e6c714c2e83', created_at='2026-12-17T14:56:44.795050', finished_at=None)]

MCP Client 已关闭！
```

这次输出里没有 `需要用户确认`。助手的对照：Agent 自己选了 `mcp__amap_maps__maps_geo`；参数是模型生成的 `{"address": "天安门广场", "city": "北京市"}`；allow rule 放行；工具结果是 JSON；最终回答是模型加工后的中文，和原始 JSON 不是同一份文本；`ReplyEndEvent` 的结束原因是 `completed`。`yield_final_msg=True` 才把最终 `Msg` 也交出来。

### 结论

在只调用已授权的 `maps_geo` 时，连接、权限、Toolkit、模型、Agent 自主调用、地理结果都有用户控制台记录。原始坐标重复为 `116.397755,39.903182`，区为东城区，`adcode` 为 `110101`。一旦模型再选未授权工具（这次是 `mcp__amap_maps__maps_regeocode`），同一次任务会再次停在确认。

---

## 步骤 9：最终实现里的复用、关闭和两个工具授权

### 目标

对话后半段说成功之后再把两种调用方式收进 `agents/assistant.py`。导出在提出 `maps_regeocode` 授权后结束，没有贴出这次收口的讨论或运行记录。下面只记录 **当前文件**，标为最终实现。解释只用文件里的注释和代码本身。

### 第一版

对话里每次测试自己 `MCPClient(...)`、`connect()`，`finally` 里 `close()`，不跨调用复用。权限是新建 `PermissionContext` 再传入新的 `AgentState`。成功记录只覆盖 `maps_geo`。

### 问题

当前文件相对对话的差异没有在这些对话记录里解释。（对话未留下可核对记录）：复用 `_mcp_client` / `_toolkit` 是在哪一次对话里加上的；`allow_rules[tool.name] = [...]` 这种写入已有 context 的方式有没有单独跑过。

### 源码

无新的 AgentScope 源码。行为仍依赖步骤 5–7 的 `Toolkit(mcps=...)`、`get_tool("maps_geo")`、`PermissionRule`、`PermissionEngine`。

### 解决

`tools/toolkit.py` 当前实现（注释为文件原文）：

```python
from agentscope.mcp import MCPClient, HttpMCPConfig
...
from config.settings import SKILLS_DIR, GAODE_API_KEY

# MCP Client 和 Toolkit 在当前进程中复用
_mcp_client: MCPClient | None = None
_toolkit: Toolkit | None = None


async def create_toolkit() -> Toolkit:
    """创建包含本地工具、Skills 和高德 MCP 工具的 Toolkit。"""

    global _mcp_client, _toolkit

    # 已经创建过则直接复用
    if _toolkit is not None:
        return _toolkit

    if not GAODE_API_KEY:
        raise ValueError("未配置 GAODE_API_KEY，请检查 .env 文件。")

    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    try:
        # 建立 MCP 连接
        await client.connect()

        # 创建包含本地工具和 MCP 工具的 Toolkit
        toolkit = Toolkit(
            tools=calculator_tools + datetime_tools,
            skills_or_loaders=[skill_loader],
            mcps=[client],
        )

        _mcp_client = client
        _toolkit = toolkit

        print("高德 MCP 连接成功！")
        print("Toolkit 创建成功！")

        return toolkit

    except Exception:
        await client.close()
        raise


def get_mcp_client() -> MCPClient:
    """获取当前 MCP Client。"""

    if _mcp_client is None:
        raise RuntimeError("MCP Client 尚未初始化。")

    return _mcp_client


async def close_toolkit() -> None:
    """关闭 MCP 连接并释放 Toolkit 资源。"""

    global _mcp_client, _toolkit

    if _mcp_client is not None:
        await _mcp_client.close()

    _mcp_client = None
    _toolkit = None
```

本地计算器、日期工具在同一文件里用 `FunctionTool(..., permission=PermissionDecision(behavior=PermissionBehavior.ALLOW, ...))` 注册进 `Toolkit(tools=...)`。那是本地工具，不是 MCP allow rule。高德工具不在 `tools=` 列表里，只通过 `mcps=[client]` 进入。

`agents/assistant.py` 里和 MCP 权限有关的当前代码（注释为文件原文）：

```python
toolkit = await create_toolkit()

# 获取 MCP Client
client = get_mcp_client()

# 获取需要授权的 MCP 工具
authorized_tools = [
    await client.get_tool("maps_geo"),
    await client.get_tool("maps_regeocode"),
]

if state is None:
    state = AgentState()

# 保留原有权限配置，只追加明确授权的 MCP 工具
allow_rules = state.permission_context.allow_rules

for tool in authorized_tools:
    allow_rules[tool.name] = [
        PermissionRule(
            tool_name=tool.name,
            rule_content=None,
            behavior=PermissionBehavior.ALLOW,
            source="userSettings",
        )
    ]

agent = agent_class(
    name=AGENT_NAME,
    system_prompt=system_prompt,
    model=model,
    toolkit=toolkit,
    state=state,
    react_config=ReActConfig(max_iters=10),
)
```

`get_tool` 的参数是服务端原名 `"maps_geo"` 和 `"maps_regeocode"`。规则 key 用的是返回对象的 `tool.name`（对话里对应前缀名）。`rule_content=None`、`ALLOW`、`source="userSettings"` 与步骤 7 相同。Agent 使用调用方传入的 `state`，没有则新建 `AgentState()`，再改这份 state 上的 `allow_rules`。

`close_toolkit()` 在 `assistant.py` 这段里没有被调用。谁在进程结束时调用它，这几段对话没有记录。（对话未留下可核对记录）

### 测试源码

当前这两个文件在本次 MCP 对话记录里没有对应的新控制台输出。

### 测试输出

（对话未留下可核对记录）

### 结论

最终实现保持：无状态 `MCPClient`，名字 `amap_maps`，`HttpMCPConfig` 的 URL 为 `https://mcp.amap.com/mcp?key=` 加上 settings 里的 `GAODE_API_KEY`；`Toolkit(..., mcps=[client])`；进程内复用同一 client 和 Toolkit；失败时 `close`，并提供 `close_toolkit()`。权限上对 `maps_geo` 与 `maps_regeocode` 各写一条空 `rule_content` 的 ALLOW 规则，再把这份 `AgentState` 交给 Agent。对话里跑通并留下控制台的，是只授权 `maps_geo` 的 Agent 调用；两个工具一起授权之后的运行输出不在对话记录中。

---

## 对话里没有留下记录的部分

1. 工具名前缀 `mcp__amap_maps__` 的拼接源码没有贴出。只看到 client 名 `amap_maps`、`list_tools` / `tool.name` 的实际字符串，以及助手说这是命名空间。
2. `MCPClient.model_post_init` 只出现在方法列表和签名 `model_post_init(self, _MCPClient__context: Any) -> None`，函数体没有贴出。`Toolkit` 上不存在 `model_post_init`。
3. `get_tool` 传给 `MCPTool` 的 `stream_progress`、`trust_annotations`、`timeout` 如何从注解或构造参数得到，没有再贴源码。
4. `ReActConfig` 的类定义没有贴出。只用过 `ReActConfig(max_iters=10)`。
5. `Toolkit(mcps=[client])` 那份「打印 schema、再经 Toolkit 调用天安门」测试的控制台没有出现。助手随后口头说已通过。
6. `await toolkit.add_tool(...)` 没有一次对应的运行输出。
7. 等待句 `I'm waiting for your permission or the external execution to finish.` 的生成源码没有贴出。
8. 高德工具 flag 那次控制台的中文标题损坏。数值按测试源码的打印顺序恢复，见步骤 6。
9. 单独对比「加 allow rule 之前 / 之后」的 `PermissionDecision` 打印没有出现。
10. 失败 B 里非流式 `reply()` 停在哪一个工具名，输出里没有。
11. 同时授权 `maps_geo` 和 `maps_regeocode` 之后的再跑输出没有出现。对话在给出修改后结束。
12. 最终实现里进程级复用、`close_toolkit()` 的调用者，以及「写入已有 `allow_rules`」这一写法的运行记录，不在这几份 MCP 对话记录里。
