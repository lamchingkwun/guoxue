<div align="center">

<p>
  <a href="https://lamchingkwun.github.io/guoxue/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/media/pavilion-night.webp">
      <img src="docs/media/pavilion.webp" width="100%" alt="天枢阁 · Tianshu Pavilion">
    </picture>
  </a>
</p>

<p>
  <a href="README.md"><img src="docs/media/lang-zh-active.png" width="96" alt="简体中文"></a>
  <a href="README_EN.md"><img src="docs/media/lang-en.png" width="120" alt="English"></a>
</p>

八字、紫微斗数与西洋占星研究平台<br>支持本地部署、离线排盘与 AI 解读

<p>
  <a href=".github/workflows/ci-contracts.yml"><img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&amp;logoColor=white"></a>
  <a href="frontend/package.json"><img alt="Node.js 22" src="https://img.shields.io/badge/Node.js-22-467643?logo=nodedotjs&amp;logoColor=white"></a>
  <a href="frontend/package.json"><img alt="Vue 3" src="https://img.shields.io/badge/Vue-3-197555?logo=vuedotjs&amp;logoColor=white"></a>
  <a href="frontend/package.json"><img alt="Vite 5" src="https://img.shields.io/badge/Vite-5-6658A7?logo=vite&amp;logoColor=white"></a>
  <a href="requirements-web.txt"><img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-007970?logo=fastapi&amp;logoColor=white"></a>
  <a href="https://github.com/lamchingkwun/guoxue/actions/workflows/ci-contracts.yml"><img alt="持续集成状态" src="https://img.shields.io/github/actions/workflow/status/lamchingkwun/guoxue/ci-contracts.yml?branch=main&amp;label=CI&amp;logo=githubactions&amp;logoColor=white"></a>
  <a href="CONTRIBUTING.md"><img alt="PRs welcome" src="https://img.shields.io/badge/PRs-welcome-27755F"></a>
  <a href="https://github.com/lamchingkwun/guoxue/stargazers"><img alt="GitHub Stars" src="https://img.shields.io/github/stars/lamchingkwun/guoxue?style=flat&amp;logo=github&amp;label=Stars&amp;color=967025"></a>
</p>

[**在线体验**](https://lamchingkwun.github.io/guoxue/)　·　[快速开始](#快速开始)　·　[开发文档](docs/developers.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/lichun-night.webp">
  <img src="docs/media/lichun.webp" width="100%" alt="在节气轮下输入 2024 年 2 月 4 日 16:28，查看四柱结果，在典籍中检索「立春」">
</picture>

</div>

## 核心功能

用同一份出生资料，对照八字、紫微斗数和西洋星盘。只记得大致时间时，可以先选一段时间，看看四柱在哪一分钟发生变化，再选具体时刻查看紫微命宫和上升星座。

<table>
  <thead>
    <tr><th width="72" align="left">功能</th><th align="left">支持内容</th></tr>
  </thead>
  <tbody>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#natal">三盘对照</a></td><td>四柱、五行与十神，紫微十二宫与主星，行星落座、宫位与相位</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#fortune">大运流年</a></td><td>十年大运及各流年、流月、流日的干支与十神</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#report">全景报告</a></td><td>五行分布、大运评分曲线、月度热力图与分章解读</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#synastry">双人合盘</a></td><td>八字合参、五行互补分析与西洋占星比较盘</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#almanac">黄历择日</a></td><td>公农历对照、节气、每日宜忌、时辰吉凶和择日提醒</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#divination">占卜工具</a></td><td>九种塔罗牌阵、六爻、梅花易数与典籍抽签。六爻支持逐爻投掷和手动录入</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#profile">命理手记</a></td><td>回看原始牌面、卦象和历次追问，也可以按笔画算姓名五格、记下梦境与后续感受</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#knowledge">典籍检索</a></td><td>按关键词查找资料，从引文跳转到对应章节</td></tr>
    <tr><td><a href="https://lamchingkwun.github.io/guoxue/#chat">AI 问答</a></td><td>结合命盘、报告或占卜结果，支持多轮问答与引文查阅</td></tr>
  </tbody>
</table>

例如，抽牌后问“第二张为什么是逆位”，解读会沿用这次的牌面和顺序。展开「查看依据」可以核对牌位、原始记录或典籍摘录。回到手记还能接着问，普通对话单独保留。

天枢阁按历法排盘、计算起运时间，按民俗规则为日签和大运评分。[今日运势](https://lamchingkwun.github.io/guoxue/#daily)列出了基础分和每项加减分的依据，评分仅供文化学习与个人参考。

<details>
<summary>桌面版工作台预览</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/studio-night.webp">
  <img src="docs/media/studio.webp" width="100%" alt="桌面工作台的今日运势、示例四柱、七日对照与日签依据">
</picture>

</details>

## 快速开始

[在线体验](https://lamchingkwun.github.io/guoxue/)可直接使用示例命盘。要在自己的电脑上运行完整应用，推荐使用 Docker Compose。

### Docker Compose

```bash
git clone https://github.com/lamchingkwun/guoxue.git
cd guoxue
docker compose up --build
```

启动后访问 [127.0.0.1:7860](http://127.0.0.1:7860/)。默认配置只允许本机访问，服务端数据保存在 `suanmin-data` 卷中。

<details>
<summary>从源码运行 · Python 3.11 或 3.12、Node.js 22 和 npm</summary>

克隆仓库后，在项目根目录创建并激活 [Python 虚拟环境](docs/deployment.md#从源码启动预览)，然后运行以下命令。

```bash
python -m pip install -r requirements-web.txt
python scripts/preview.py --build
```

访问 [127.0.0.1:8796](http://127.0.0.1:8796/)。首次构建会安装前端依赖，后续启动可省略 `--build`，修改前端后再重新构建。

</details>

## 模型接入

本地部署默认关闭服务端模型，排盘、生成报告和检索典籍均无需 API Key。AI 问答提供通俗、考据和简明三种回答风格。

- **浏览器直连**　工作台的「偏好与模型 → 配置自己的模型」支持 Ollama 和兼容 OpenAI Chat Completions 的服务。密钥默认只保存在当前标签页。
- **服务端接入**　使用源码部署时，将 [`.env.example`](.env.example) 复制为 `.env`，填写 `LLM_MODEL`、`LLM_BASE_URL` 和 `LLM_API_KEY`，再用 `python scripts/preview.py --online` 启动。密钥只保存在服务端。默认的 Docker Compose 配置不会把这份文件传入容器。

## 技术架构

[前端](frontend/src/)使用 Vue 3、Pinia 和 ECharts，可在浏览器内独立完成四柱排盘、黄历计算与典籍检索。网页版的紫微斗数、西洋占星、双人合盘与全景报告需要连接 [FastAPI 服务](backend/)，该服务可部署在本机，使用 SQLite 保存档案与对话。

[知识库](docs/knowledge.md)包含八字、黄历民俗和占星塔罗三个类别的 50 篇整理稿，共 668 个可检索片段。每条引文保留文件路径、章节和行号，便于核对上下文。整理稿包含转述和注释，引用古籍原文时请核对版本。

## 开发者接口

[`suanmin`](suanmin/) 是独立的 Python 工具包，无需启动 Web 服务即可计算四柱、紫微斗数和黄历，排六爻或检索本地典籍。安装需要 Python 3.10 或更高版本，以下命令在仓库根目录执行。

```bash
python -m pip install .
suanmin bazi 2024-02-04 --time 16:28
```

```python
from suanmin import bazi, liuyao, ziwei

date, time = "2024-02-04", "16:28"
chart = bazi(date, time)["bazi"]
print(chart["year"], chart["month"])  # 甲辰 丙寅
print(ziwei(date, time)["bureau"])    # 土五局
print(liuyao([6, 7, 7, 7, 7, 7], "甲子")["title"])  # 天风姤 → 乾为天
```

- [JavaScript](examples/offline.mjs) 提供四柱、黄历、六爻和检索接口，可在 Node.js 或浏览器项目中独立使用。
- [REST](docs/developers.md#本机-rest) 通过本机 HTTP 服务提供 Python 包的五项功能，[MCP](docs/developers.md#mcp-标准输入输出) 客户端可通过标准输入输出调用同一组工具。

[开发指南](docs/developers.md) · [示例代码](examples/) · [节气交接对照 Notebook](examples/calendar.ipynb) · [自定义知识库](docs/developers.md#自定义知识库)

## 数据与隐私

选择「仅在此设备保存」后，档案、报告和对话保存在当前浏览器。切换到服务模式后，工作台显示所连接服务中的记录。两种模式的数据各自独立，切换时不会自动合并。

手记保存在当前浏览器，按存储模式和所连接的服务分开。换设备或清除浏览器数据前，可在「个人中心 → 备份与隐私」导出包含手记的加密备份。

选择在线解读时，模型可能收到本次问题、相关盘面或摘录和最近四轮追问。手记的后记不参与解读。三盘独立解读会分别请求模型再汇总，包含自动纠错在内，最多发起八次解读请求。远程服务可能按用量计费。

## 贡献与致谢

[贡献指南](CONTRIBUTING.md) · [问题反馈](https://github.com/lamchingkwun/guoxue/issues) · [安全与隐私](SECURITY.md) · [部署与备份](docs/deployment.md)

感谢 [Know-your-fate](https://github.com/tf1993614/Know-your-fate)、[lunar-python](backend/tools/vendor/NOTICE-lunar-python.md)、[lunar-javascript](https://github.com/6tail/lunar-javascript) 和 [PyMeeus](backend/tools/vendor/NOTICE-pymeeus.md)。项目整体许可证尚未确定，第三方代码与素材的许可见[来源清单](docs/licenses.md)。
