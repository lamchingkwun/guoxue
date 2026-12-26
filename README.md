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

八字排盘、大运流年与典籍检索，可在本地运行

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

[**在线体验**](https://lamchingkwun.github.io/guoxue/)　·　[本地运行](#本地运行)　·　[开发文档](docs/developers.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/lichun-night.webp">
  <img src="docs/media/lichun.webp" width="100%" alt="在节气轮下输入 2024 年 2 月 4 日 16:28，查看四柱结果，在典籍中检索「立春」">
</picture>

</div>

## 立春前后的一分钟

在[首页](https://lamchingkwun.github.io/guoxue/)填入 **2024 年 2 月 4 日**，先用北京时间 **16:27** 排盘，再点「重排」，把时间改成 **16:28**。

| 北京时间 | 年柱 | 月柱 | 日柱 | 时柱 |
| :--- | :---: | :---: | :---: | :---: |
| 16:27 | 癸卯 | 乙丑 | 戊戌 | 庚申 |
| 16:28 | **甲辰** | **丙寅** | 戊戌 | 庚申 |

这一分钟恰好跨过立春。天枢阁按立春交节的时刻换年，寅月也从这一刻开始，所以年柱从癸卯变为甲辰，月柱从乙丑变为丙寅，日柱和时柱都没变。

在[典籍知识库](https://lamchingkwun.github.io/guoxue/#knowledge)切到「黄历民俗」，搜索「立春」就能查到这条规则。仓库里也能读到[「春季六节气」的立春条目](knowledge_base/huangli_folklore/ershisi-jieqi-minsu.md?plain=1#L27-L29)。

如果只知道出生日期，可以留空时间，先排三柱。遇到交节日，年柱和月柱以当天中午为参考。

## 看懂一张命盘

- **查日主和十神**　上面两张盘的日主都是戊土。展开「查阅依据」能读到十神的推导规则，也可以点「继续提问」，问一句「对戊土来说，甲木和乙木分别是什么十神？」
- **看大运和流年**　保存带出生时间和性别的档案，在「大运流年」中选一个十年，再逐年、逐月查看。要把大运曲线和五行分布放在一起看，打开「全景报告」即可。
- **查日签的分数**　在「今日运势」点击「民俗评分」查看基础分和每一项加减分，点「日签依据」可以继续追问。工作台还提供黄历择日、双人合盘、塔罗和抽签。

<details>
<summary>查看桌面版工作台</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/studio-night.webp">
  <img src="docs/media/studio.webp" width="100%" alt="桌面工作台的今日运势、示例四柱、七日对照与日签依据">
</picture>

</details>

## 本地运行

排盘和查典籍无需账号或 API Key。准备好 Python 3.11 或 3.12、Node.js 22 和 npm，建议在 [Python 虚拟环境](docs/deployment.md#从源码启动预览)中安装依赖。

```bash
git clone https://github.com/lamchingkwun/guoxue.git
cd guoxue
python -m pip install -r requirements-web.txt
python scripts/preview.py --build
```

打开 [127.0.0.1:8796](http://127.0.0.1:8796/)，点「先看示例」就能试用。下次启动只需运行 `python scripts/preview.py`，改过前端再加 `--build`。

<details>
<summary>使用 Docker</summary>

在仓库根目录运行 `docker compose up --build`，然后访问 [127.0.0.1:7860](http://127.0.0.1:7860/)。容器把服务端记录存入命名卷，详见[本机部署与备份](docs/deployment.md)。

</details>

<details>
<summary>接入自己的 AI 模型</summary>

浏览器直连时，在工作台打开「偏好与模型 → 配置自己的模型」，密钥默认只保存在当前标签页。

如果希望密钥留在本机服务端，将 [`.env.example`](.env.example) 复制为项目根目录的 `.env`，填写 `LLM_MODEL`、`LLM_BASE_URL` 和 `LLM_API_KEY`。停止预览服务后，运行 `python scripts/preview.py --online`。默认预览不加载这份配置。

使用远程模型时，所选服务会收到问题和相关上下文，可能产生费用。

</details>

## 在代码里排盘

只需要历法计算和典籍检索，可以在仓库根目录运行 `python -m pip install .` 安装离线工具，无需启动网页服务。

```python
from suanmin import bazi, search

for time in ("16:27", "16:28"):
    print(time, bazi("2024-02-04", time)["bazi"])

hit = search("立春", limit=1)["chunks"][0]
print(hit["chunk_id"], hit["source_file"], hit["line"])
```

运行后会得到上表的两组四柱，还能看到「立春」条目 `HL-JQMS-003` 的文件路径和行号。习惯用命令行的话，可以直接运行下面两条命令。

```bash
suanmin bazi 2024-02-04 --time 16:28
suanmin search 立春 --limit 1
```

[Python 示例](examples/offline.py) · [JavaScript 示例](examples/offline.mjs) · [Notebook](examples/calendar.ipynb) · [REST 与 MCP](docs/developers.md) · [历法对照测试](scripts/calendar_parity.py)

## 数据与来源

**档案与备份**　选择「仅在此设备保存」时，档案、报告和对话保存在当前浏览器。服务模式下，记录由所连接的服务保存，本机预览默认使用 `.preview/` 目录。换设备或清理浏览器前，可在「个人中心 → 备份与隐私」导出加密备份。

**典籍与评分**　[资料库](docs/knowledge.md)收录了 50 篇整理稿，共 668 个片段，包含转述和注释。引用古籍原文时请核对版本。日签和大运评分按传统民俗规则计算，供文化学习和个人参考。

## 参与项目

欢迎[补一组交节测试、校对一条引文](CONTRIBUTING.md)，或[反馈使用中遇到的问题](https://github.com/lamchingkwun/guoxue/issues)。涉及安全或个人信息时，请参阅[安全与隐私](SECURITY.md)。

感谢 [Know-your-fate](https://github.com/tf1993614/Know-your-fate)、[lunar-python](backend/tools/vendor/NOTICE-lunar-python.md)、[lunar-javascript](https://github.com/6tail/lunar-javascript) 和 [PyMeeus](backend/tools/vendor/NOTICE-pymeeus.md)。项目整体许可证尚未确定，第三方代码与素材的许可见[来源清单](docs/licenses.md)。
