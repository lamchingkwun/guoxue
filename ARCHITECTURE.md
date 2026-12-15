# SuanminAgent 架构

```mermaid
flowchart TD
  Home[首页与节气轮] --> Local[浏览器历法]
  Home --> Studio[Vue 工作台]
  Studio --> Local
  Studio --> Text[静态整理稿与检索索引]
  Studio --> Device[当前浏览器的记录]
  Studio -->|应用服务模式| API[FastAPI /api]
  Studio -.->|主动开启直连| Provider[选定的模型端点]
  API --> Data[按访客隔离的 SQLite 记录]
  API --> Pipeline[问题检查与任务编排]
  Pipeline --> Tools[Python 历法与工具]
  Pipeline --> KB[分库检索]
  Pipeline -.->|服务端配置模型时| Provider
  Pipeline --> Check[回答核验与规则回退]
  Source[Markdown 整理稿] --> KB
  Source -->|构建时导出| Text
  SDK[Python SDK · CLI · REST · MCP] --> Tools
  SDK -->|独立文本匹配| Text
```

## 一次阅读经过哪些边界

1. [首页](frontend/src/Start.vue)使用[浏览器历法](frontend/src/engine/localBaziEngine.js)计算。未保存时，排盘本身无需调用应用 API。向前或向后浏览节气只改变当前展示。
2. [工作台](frontend/src/App.vue)按需加载，记录由[共享状态](frontend/src/stores/agent.js)管理。浏览器模式读取[本机记录](frontend/src/engine/records.js)，应用模式通过 [API](frontend/src/utils/api.js)请求[应用服务](backend/main.py)。访客标识用于隔离，不提供身份验证。
3. 无模型时，本机问答显示相关段落，服务端可以组合工具与引文。服务端生成经[编排](backend/orchestrator/pipeline.py)和[核验](backend/orchestrator/verifier.py)后输出。手动开启的[浏览器直连](frontend/src/engine/directLlmClient.js)独立工作，逐段接收外部回答。
4. 数据导入由[备份校验](backend/storage/backup.py)和存储事务处理。可选快照在[浏览器端](frontend/src/engine/vault.js)加密后传输。常规服务器档案和本机网页存储均不自动获得快照加密。
5. [静态站构建](frontend/scripts/build-pages.mjs)只从固定文案和公开构建资源生成说明页与缓存清单。Service Worker 不缓存 API 响应。运行库、日志、配置与课程文件应留在构建范围之外。

## 可以独立复用的部分

| 入口 | 依赖 | 用途 |
| --- | --- | --- |
| [Python](suanmin/) | 本地安装核心包，REST 与 MCP 按需安装 | 历法、基础检索和自定义 Markdown |
| [JavaScript](frontend/src/sdk.js) | 前端锁文件中的历法库 | 四柱、黄历与调用方提供的 JSON 检索 |
| [完整服务](backend/main.py) | Python 服务依赖和数据目录 | 资料、混合检索、问答编排、可选管理与同步 |
| [静态 Web](frontend/) | 构建时 Node.js，运行时浏览器 | 本机排盘、典籍阅读和本地记录 |

核心包与完整应用共享历法源码，但检索方式和接口不同。独立 REST 监听 8765，使用 `/v1`。应用预览监听 8796，使用 `/api`。扩展只通过本地代码显式注册，详见[接口示例](docs/developers.md)。
