# 可运行示例

在仓库根目录使用 Python 3.12 执行。示例日期和手记均为虚构，运行时不需要账号、模型或 API Key。首次安装构建工具和可选依赖需要网络或本地缓存。

| 目标 | 安装 | 运行 |
| --- | --- | --- |
| 四柱、黄历、紫微和引文 | `python -m pip install .` | `python examples/offline.py` |
| 在 Node.js 中排盘和检索 | `npm --prefix frontend ci` | `node examples/offline.mjs` |
| 在 Notebook 对照交节前后 | 给 Python 内核安装本地包 | 打开 [calendar.ipynb](calendar.ipynb) 依次执行 |
| 只查[示例手记](knowledge/seasons.md) | 同上 | `suanmin search 立春 --kb examples/knowledge` |
| 通过本机 REST 获取结果 | `python -m pip install ".[api]"` | 在一个终端运行 `suanmin serve`，另一个运行 `python examples/rest.py` |
| 通过 MCP 调用工具 | `python -m pip install ".[mcp]"` | `python examples/mcp_client.py` 会自动启动和关闭子进程 |
| 增加“下一节气”工具 | 安装对应的可选依赖 | `python examples/extension.py serve` 或 `python examples/extension.py mcp` |

运行 [offline.py](offline.py) 应先看到 `己卯、丙子、戊午、戊午` 四柱，再看到农历日期、紫微五行局、引文编号和手记原句。手记里的“第一颗新芽”可以用来检查是否切换到了自定义库。

启用扩展示例前请停止同端口的服务。REST 提供 `POST /v1/next_term`，传入 `{"date":"2026-04-06"}` 应返回“谷雨”。MCP 客户端可将启动参数改为该脚本的绝对路径和 `mcp`。

完整参数、证据范围和 MCP 客户端配置见[开发指南](../docs/developers.md)。
