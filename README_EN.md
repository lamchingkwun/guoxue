<div align="center">

<p>
  <a href="https://lamchingkwun.github.io/guoxue/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/media/pavilion-night.webp">
      <img src="docs/media/pavilion.webp" width="100%" alt="Tianshu Pavilion · 天枢阁">
    </picture>
  </a>
</p>

<p>
  <a href="README.md"><img src="docs/media/lang-zh.png" width="96" alt="简体中文"></a>
  <a href="README_EN.md"><img src="docs/media/lang-en-active.png" width="120" alt="English"></a>
</p>

A self-hosted toolkit for BaZi, Zi Wei Dou Shu and Western astrology<br>Offline charts and optional AI readings

<p>
  <a href=".github/workflows/ci-contracts.yml"><img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&amp;logoColor=white"></a>
  <a href="frontend/package.json"><img alt="Node.js 22" src="https://img.shields.io/badge/Node.js-22-467643?logo=nodedotjs&amp;logoColor=white"></a>
  <a href="frontend/package.json"><img alt="Vue 3" src="https://img.shields.io/badge/Vue-3-197555?logo=vuedotjs&amp;logoColor=white"></a>
  <a href="frontend/package.json"><img alt="Vite 5" src="https://img.shields.io/badge/Vite-5-6658A7?logo=vite&amp;logoColor=white"></a>
  <a href="requirements-web.txt"><img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-007970?logo=fastapi&amp;logoColor=white"></a>
  <a href="https://github.com/lamchingkwun/guoxue/actions/workflows/ci-contracts.yml"><img alt="CI status" src="https://img.shields.io/github/actions/workflow/status/lamchingkwun/guoxue/ci-contracts.yml?branch=main&amp;label=CI&amp;logo=githubactions&amp;logoColor=white"></a>
  <a href="CONTRIBUTING.md"><img alt="PRs welcome" src="https://img.shields.io/badge/PRs-welcome-27755F"></a>
  <a href="https://github.com/lamchingkwun/guoxue/stargazers"><img alt="GitHub Stars" src="https://img.shields.io/github/stars/lamchingkwun/guoxue?style=flat&amp;logo=github&amp;label=Stars&amp;color=967025"></a>
</p>

[**Live demo**](https://lamchingkwun.github.io/guoxue/)　·　[Quick start](#quick-start)　·　[Docs](docs/developers.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/lichun-night.webp">
  <img src="docs/media/lichun.webp" width="100%" alt="February 4, 2024 at 16:28, the Four Pillars chart and search results for 立春">
</picture>

</div>

## Features

Tianshu Pavilion builds three charts from a single birth record. If you only know an approximate birth time, select a range to see when the Four Pillars change. Choose a specific time to compare the Zi Wei Dou Shu Life Palace and Western ascendant.

| Workspace | Available tools |
| --- | --- |
| [Birth charts](https://lamchingkwun.github.io/guoxue/#natal) | Four Pillars, Five Elements and Ten Gods, the twelve Zi Wei palaces and their main stars, planetary signs, houses and aspects |
| [Cycles](https://lamchingkwun.github.io/guoxue/#fortune) | Explore ten-year cycles by year, month and day, including the stems, branches and Ten Gods for each period |
| [Reports](https://lamchingkwun.github.io/guoxue/#report) | Five Element distribution, cycle scores, a monthly heatmap and interpretations by chapter |
| [Synastry](https://lamchingkwun.github.io/guoxue/#synastry) | Compare two BaZi charts, their elemental balance and a Western synastry chart |
| [Almanac](https://lamchingkwun.github.io/guoxue/#almanac) | Gregorian and lunar dates, solar terms, traditional daily and hourly guidance, and reminders |
| [Divination](https://lamchingkwun.github.io/guoxue/#divination) | Nine tarot spreads, six-line I Ching casts (Liu Yao), Plum Blossom Numerology and fortune sticks |
| [Journal](https://lamchingkwun.github.io/guoxue/#profile) | Revisit a draw, follow up on a reading or add a reflection. The divination workspace also includes name stroke counts and dream notes |
| [Library](https://lamchingkwun.github.io/guoxue/#knowledge) | Search Chinese texts on BaZi, calendar customs, astrology and tarot. Follow citations to the relevant sections |
| [AI chat](https://lamchingkwun.github.io/guoxue/#chat) | Ask follow-up questions about a chart, report or reading. Choose a conversational, source-focused or concise response |

After drawing cards, ask about the second card and expand 查看依据 to see its original position and orientation. The journal keeps the draw and its follow-ups separate from regular chat.

Calendar rules determine the charts and cycle dates. Scores reflect traditional conventions and are intended for cultural study and personal reflection. The [daily reading](https://lamchingkwun.github.io/guoxue/#daily) shows the starting score and the rule behind each adjustment. Parts of the workspace and the reference library are in Chinese.

<details>
<summary>Desktop preview</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/studio-night.webp">
  <img src="docs/media/studio.webp" width="100%" alt="Desktop workspace with a daily reading, sample chart and seven-day comparison">
</picture>

</details>

## Quick start

The [live demo](https://lamchingkwun.github.io/guoxue/) includes a sample chart. To run the full application on your computer, use Docker Compose.

### Docker Compose

```bash
git clone https://github.com/lamchingkwun/guoxue.git
cd guoxue
docker compose up --build
```

Open [127.0.0.1:7860](http://127.0.0.1:7860/). The default configuration binds to the loopback interface and stores server data in the `suanmin-data` volume.

<details>
<summary>Run from source · Python 3.11 or 3.12, Node.js 22 and npm</summary>

After cloning the repository, activate a [Python virtual environment](docs/deployment.md#从源码启动预览) and run these commands from the repository root.

```bash
python -m pip install -r requirements-web.txt
python scripts/preview.py --build
```

Open [127.0.0.1:8796](http://127.0.0.1:8796/). The first build installs frontend dependencies. Omit `--build` on subsequent runs unless you have changed the frontend.

</details>

## Model configuration

Local deployments start with the server-side model disabled. Charts, reports and library searches work without an API key.

- **Browser connection.** Under 偏好与模型 → 配置自己的模型, choose Ollama or a service compatible with OpenAI Chat Completions. By default, the key stays in the current tab.
- **Server connection.** When running from source, copy [`.env.example`](.env.example) to `.env`, set `LLM_MODEL`, `LLM_BASE_URL` and `LLM_API_KEY`, then start the app with `python scripts/preview.py --online`. The key stays on the server. The default Docker Compose configuration does not pass this file to the container.

## Architecture

The [frontend](frontend/src/) uses Vue 3, Pinia and ECharts. It calculates BaZi charts, looks up almanac dates and searches the library in the browser. The web app uses a [FastAPI backend](backend/) for Zi Wei Dou Shu, Western astrology, synastry and full reports. This service can run locally and stores profiles and conversations in SQLite.

The [library](docs/knowledge.md) contains 668 searchable passages from 50 Chinese documents. Citations include the source file, section and line number. The documents contain summaries and commentary, so check the original edition before quoting a classical text.

## Developer interfaces

The offline [`suanmin`](suanmin/) package provides BaZi, Zi Wei Dou Shu, almanac, Liu Yao and search functions without a web server. Install it from the repository root with Python 3.10 or later.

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

- [JavaScript](examples/offline.mjs) provides BaZi, almanac, Liu Yao and search functions for Node.js and browser projects.
- [REST](docs/developers.md#本机-rest) exposes all five Python functions over local HTTP. [MCP](docs/developers.md#mcp-标准输入输出) exposes the same tools to clients that support stdio.

[Developer guide](docs/developers.md) · [Examples](examples/) · [Solar term notebook](examples/calendar.ipynb) · [Custom libraries](docs/developers.md#自定义知识库)

## Data and privacy

**Device mode** keeps profiles, reports and conversations in the current browser. **Service mode** uses records on the connected server. The two stores remain separate when you switch modes.

Journal entries stay in the browser, separate for each storage mode and service. Before switching devices or clearing browser data, export an encrypted backup including the journal from 个人中心 → 备份与隐私.

Online readings may send the question, relevant chart details or excerpts and the last four exchanges to a model. Personal reflections added later stay out of the request. The optional three-chart reading requests separate interpretations followed by a synthesis, with up to eight requests including corrections. Provider charges may apply.

## Contributing and credits

[Contributing](CONTRIBUTING.md) · [Issues](https://github.com/lamchingkwun/guoxue/issues) · [Security and privacy](SECURITY.md) · [Deployment and backups](docs/deployment.md)

Thanks to [Know-your-fate](https://github.com/tf1993614/Know-your-fate), [lunar-python](backend/tools/vendor/NOTICE-lunar-python.md), [lunar-javascript](https://github.com/6tail/lunar-javascript) and [PyMeeus](backend/tools/vendor/NOTICE-pymeeus.md). A project-wide license is pending. See the [source and license inventory](docs/licenses.md) for third-party materials.
