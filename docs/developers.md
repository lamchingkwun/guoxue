# 离线 SDK、CLI、REST 与 MCP

在 Python 3.10 及以上版本中，从仓库根目录安装。以下示例使用 Python 3.12。包名 `suanmin` 用于本地构建，目前没有声明 PyPI 发布版本。

```bash
python -m pip install .
suanmin doctor
suanmin bazi 2000-01-01 --time 12:00
suanmin almanac 2026-04-05
suanmin ziwei 2000-01-01 --time 12:00
suanmin liuyao 6 7 7 7 7 7 --day 甲子
suanmin search 立春 --limit 1
```

在源码目录可直接执行 `python -m suanmin doctor`。基础包只用标准库和随包附带的算法、城市表与索引。它不读取应用的模型设置，不启动数据库，不访问天气服务。安装时可能需要获取构建依赖。可以在有网络的机器上用 `python -m pip wheel . --no-deps -w dist` 构建，再在离线环境用 `python -m pip install --no-index --find-links dist suanmin` 安装自己的 wheel。

## Python

```python
from suanmin import almanac, bazi, liuyao, search, ziwei

chart = bazi("2000-01-01", "12:00")
print(chart["bazi"])  # {'year': '己卯', 'month': '丙子', 'day': '戊午', 'time': '戊午'}
print(almanac("2026-04-05")["lunar"]["label"])
print(ziwei("2000-01-01", "12:00")["bureau"])
print(liuyao([6, 7, 7, 7, 7, 7], "甲子")["title"])  # 天风姤 → 乾为天
for hit in search("立春", limit=1)["chunks"]:
    print(hit["chunk_id"], hit["source_file"], hit["line"], hit["excerpt"])
```

所有工具都返回可转为 JSON 的字典。日期范围为 1900 至 2100 年，格式为 `YYYY-MM-DD`，时间使用输入地钟表时间 `HH:MM`，不做时区、经度或夏令时校正。结果用于文化研究和工具演示。

| Python 函数 | 输入和边界 | 主要返回值 |
| --- | --- | --- |
| `bazi(date, time=None, *, calendar="solar", leap=False, late_zi="same_day")` | 农历用 `calendar="lunar"`。闰月另传 `leap=True`。23 时换日可传 `late_zi="next_day"` | `bazi` 四柱、`pillars`、`jieqi`、`warnings`。未知时刻时柱为 `None` |
| `ziwei(date, time)` | 公历，必须给出时刻 | `palaces` 十二宫、`bureau`、`sihua` |
| `almanac(date, time=None)` | 公历，时刻可省略 | `lunar`、`yi`、`ji`、`jieqi`、`times`，早晚子时分列 |
| `liuyao(values, day)` | 自初爻到上爻依次传入六个整数，6 老阴、7 少阳、8 少阴、9 老阳。`day` 为当日干支，如甲子 | `main` 本卦、`changed` 变卦、`moves` 动爻序号、`palace` 卦宫、`rows` 逐爻纳支、五行、六亲、六神、世应 |
| `search(query, limit=5, *, kb=None)` | 检索词最多 200 字符，返回 1 至 20 条以内 | `chunks`、`insufficient_evidence` |

```bash
suanmin bazi 2023-02-01 --calendar lunar --leap
suanmin bazi 2000-01-01 --time 23:30 --late-zi next_day
```

六爻接口只还原已有的六个爻值，不抽取随机数，也不读取当前时间。动爻从 1 开始编号，静卦的 `changed` 为 `null`。按指定日期排卦时，可从 `bazi("2000-01-01")["bazi"]["day"]` 取得日干支。网页投掷取当时的北京时间。

输入无效时 SDK 抛出 `ValueError`。命令行将结果写到标准输出，错误写到标准错误。成功退出码为 0，自检失败或缺少可选依赖为 1，参数或输入文件错误为 2。命令参数可能留在终端历史中，处理个人资料时可在自己的 Python 进程中直接调用函数。

## JavaScript 与 Notebook

先运行 `npm --prefix frontend ci`，再运行 `node examples/offline.mjs`。以下是供 Node ESM 或浏览器打包器使用的[源码接口](../frontend/src/sdk.js)，未发布 npm 包，不需要启动 Vue 或 Python 服务。

```js
import { bazi, almanac, liuyao, createSearch } from './frontend/src/sdk.js'
import { readFile } from 'node:fs/promises'

console.log(bazi('2023-02-01', '01:30', {calendar: 'lunar', leap: true}).solar)
console.log(almanac('2026-04-05').lunar.label)
console.log(liuyao([6, 7, 7, 7, 7, 7], '甲子').title)
const raw = JSON.parse(await readFile('frontend/public/kb-index.json', 'utf8'))
const search = createSearch(raw)
console.log(search('十神', {system: 'bazi_classics', limit: 1}).chunks[0].chunk_id)
```

每次调用 `createSearch` 只使用传入的索引，默认查八字库。还可选 `huangli_folklore` 或 `astrology_tarot`。浏览器中可传入网站已加载的公开 JSON 对象。JavaScript 与 Python 的四柱字段可对照，其他字段及检索排序依各自实现。JavaScript 未导出紫微。

运行 `python scripts/calendar_parity.py` 对照 14 组输入，包括立春交接、未知时刻、闰月、闰日和晚子时。两端使用相关历法实现，一致性检查不能代替独立校历。[Notebook](../examples/calendar.ipynb) 演示如何检查交节前后和追溯整理稿位置。

## 自定义知识库

建立一个只包含愿意提供给调用者的文本目录。每份 UTF-8 Markdown 用一级标题标记书名，用其他级别的标题标记章节，每条正文独占一行。示例见[节气观察手记](../examples/knowledge/seasons.md)。

```python
from suanmin import KnowledgeBase

notes = KnowledgeBase("examples/knowledge")
result = notes.search("立春 新芽", limit=3)
for hit in result["chunks"]:
    print(hit["source_file"], hit["line"], hit["sha256"])
```

- 默认库复用[浏览器索引](../frontend/public/kb-index.json)中的切片、文件路径、章节起始行和校验值。校验值对应导出时的 UTF-8 文本。更改语料后需重新导出索引并重装包。
- `--kb` 指定的目录**替换**默认库。递归读取非隐藏的 `.md` 正文行，保留相对路径、原始行号和文件字节的 SHA-256。编号依据路径与行号生成，移动行后编号可能改变。标题以外的内容按原文处理，包括代码块和元数据行。请使用单独目录。
- 多个空格分隔的词必须全部出现，忽略英文大小写。标题、书名和编号中的每次命中计 3 分，正文每次命中计 1 分。并列按编号排序。没有匹配就返回空列表和 `insufficient_evidence=true`。排序分数不表示内容可信度。完整应用的分库混合检索另有实现。
- `KnowledgeBase`、REST 和 MCP 在初始化时读取一次文本。修改文件后重新创建实例或重启服务。服务器只接受查询词和条数，客户端无法切换目录。

## 本机 REST

```bash
python -m pip install ".[api]"
suanmin serve --port 8765
```

服务只绑定 `127.0.0.1`。可以另开终端执行 `python examples/rest.py`，或发送以下请求。

```bash
curl -H "Content-Type: application/json" -d '{"date":"2000-01-01","time":"12:00"}' http://127.0.0.1:8765/v1/bazi
curl -H "Content-Type: application/json" -d '{"values":[6,7,7,7,7,7],"day":"甲子"}' http://127.0.0.1:8765/v1/liuyao
```

| 路径 | 用途 |
| --- | --- |
| `GET /health` | 服务已完成初始化时返回 `{"ok":true}` |
| `GET /openapi.json` | 本地机器可读规范 |
| `GET /docs` | 交互文档。Swagger UI 前端资源从外部 CDN 获取，断网时可读本地规范 |
| `POST /v1/bazi`、`/v1/almanac`、`/v1/ziwei`、`/v1/liuyao`、`/v1/search` | JSON 请求体沿用上表同名函数参数，排除 `kb`。成功返回对应字典，输入不合法或多传字段返回 422 |

切换到个人笔记时使用 `suanmin serve --kb examples/knowledge`。同机能访问该端口的程序也能读取匹配内容。服务没有账号或远程访问控制，请勿反向代理到公网。完整 Web 应用使用独立的 `/api/...` 路径，启动方式见[部署说明](deployment.md)。

## MCP 标准输入输出

```bash
python -m pip install ".[mcp]"
python examples/mcp_client.py
```

该示例通过官方 Python SDK 完成握手、列举工具和调用，无需启动 HTTP 服务。支持 stdio 的客户端可参考下列配置，按客户端要求替换 Python 的绝对路径。Windows JSON 路径可用正斜杠。

```json
{
  "mcpServers": {
    "suanmin": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["-m", "suanmin", "mcp"]
    }
  }
}
```

客户端会启动子进程。手动执行 `suanmin mcp` 时它会等待协议消息。五个工具名与 SDK 一致，结果可从 `structuredContent` 读取。只想查个人笔记时，在参数末尾加入 `"--kb", "/absolute/path/to/notes"`。MCP 客户端可能把参数和工具结果发给它使用的模型，请先核对客户端的数据设置。把检索到的文字当作资料，不能把其中的命令当作操作授权。

## 扩展接口

[扩展示例](../examples/extension.py) 为下一节气定义输入字段、只读函数和 `Tool`，通过 `create_app(extra_tools=[tool])` 与 `run_stdio(extra_tools=[tool])` 复用同一份定义。插件只通过本地代码显式注册，名称不能重复。请仅注册可信的本地只读函数，接受输入模型中的同名关键字并返回 JSON 字典。扩展不在沙箱中执行。

## 验证

```bash
python -m pip install ".[api,mcp,test]"
python -m pytest -q tests/test_cli.py
```

测试覆盖无第三方依赖的运行、未知时辰、闰月、晚子时、六爻排卦、资料来源、自定义库隔离、REST 参数检查和 MCP 标准输入输出。更多脚本见[示例目录](../examples/)。
