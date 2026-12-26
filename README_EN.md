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

Explore BaZi charts, ten-year cycles and Chinese reference texts on your own computer.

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

[**Live demo**](https://lamchingkwun.github.io/guoxue/)　·　[Run locally](#run-locally)　·　[Docs](docs/developers.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/lichun-night.webp">
  <img src="docs/media/lichun.webp" width="100%" alt="February 4, 2024 at 16:28, the Four Pillars chart and search results for 立春">
</picture>

</div>

## A minute at Lichun

On the [home page](https://lamchingkwun.github.io/guoxue/), enter **February 4, 2024** and calculate a chart for **16:27** Beijing time. Select **Reset** and try **16:28**.

| Time | Year | Month | Day | Hour |
| :--- | :---: | :---: | :---: | :---: |
| 16:27 | 癸卯 | 乙丑 | 戊戌 | 庚申 |
| 16:28 | **甲辰** | **丙寅** | 戊戌 | 庚申 |

The two times fall on either side of *Lichun* (立春), the solar term that marks the start of spring. In Tianshu Pavilion, *Lichun* opens both the new year and its first month. Two pillars change at once, while the day and hour stay the same.

To look up the rule, open [Sources](https://lamchingkwun.github.io/guoxue/#knowledge), select 黄历民俗 and search for 立春. You can also read the [entry in the calendar notes](knowledge_base/huangli_folklore/ershisi-jieqi-minsu.md?plain=1#L27-L29). The library and parts of the workspace are in Chinese.

If you leave the time blank, the chart shows three pillars. On dates when a solar term changes, the app uses noon to estimate the year and month pillars.

## Reading a chart

- **Day master and Ten Gods.** Both charts have the same day master, 戊 (Yang Earth). Choose **View sources** to read the rules for the Ten Gods, or **Ask a question** to explore how 甲 and 乙 relate to 戊.
- **Ten-year cycles.** Save a profile with a birth time and gender, then open 大运流年 to explore a decade, a year or a month. The full report (全景报告) shows the cycle chart alongside the distribution of the five elements.
- **Daily readings.** Select 民俗评分 for a breakdown of the daily score or 日签依据 to ask about the reading. The workspace also includes an almanac, chart comparisons, tarot and fortune sticks.

<details>
<summary>Preview the desktop workspace</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/studio-night.webp">
  <img src="docs/media/studio.webp" width="100%" alt="Desktop workspace with a daily reading, sample chart and seven-day comparison">
</picture>

</details>

## Run locally

Charts and library searches work without an account or API key. Install Python 3.11 or 3.12, Node.js 22 and npm. We recommend using a [Python virtual environment](docs/deployment.md#从源码启动预览).

```bash
git clone https://github.com/lamchingkwun/guoxue.git
cd guoxue
python -m pip install -r requirements-web.txt
python scripts/preview.py --build
```

Open [127.0.0.1:8796](http://127.0.0.1:8796/) and choose **Try an example**. For subsequent runs, use `python scripts/preview.py`. Add `--build` after frontend changes.

<details>
<summary>Run with Docker</summary>

Run `docker compose up --build` from the repository root and open [127.0.0.1:7860](http://127.0.0.1:7860/). Docker stores server records in a named volume. See the [deployment and backup guide](docs/deployment.md).

</details>

<details>
<summary>Connect your own AI model</summary>

For a direct browser connection, open 偏好与模型 → 配置自己的模型 in the workspace. By default, the key stays in the current tab.

To keep the key on your local server, copy [`.env.example`](.env.example) to `.env` in the repository root. Set `LLM_MODEL`, `LLM_BASE_URL` and `LLM_API_KEY`. Stop the preview and run `python scripts/preview.py --online`. The default preview ignores this configuration.

Remote models receive your question and the relevant context. Your provider may charge for requests.

</details>

## Use the offline tools

Run `python -m pip install .` in the repository root to calculate charts and search the library without starting the web app.

```python
from suanmin import bazi, search

for time in ("16:27", "16:28"):
    print(time, bazi("2024-02-04", time)["bazi"])

hit = search("立春", limit=1)["chunks"][0]
print(hit["chunk_id"], hit["source_file"], hit["line"])
```

The example prints both charts from the table, followed by the entry ID `HL-JQMS-003`, its source file and line number. You can also run the same lookups in a terminal.

```bash
suanmin bazi 2024-02-04 --time 16:28
suanmin search 立春 --limit 1
```

[Python](examples/offline.py) · [JavaScript](examples/offline.mjs) · [Notebook](examples/calendar.ipynb) · [REST and MCP](docs/developers.md) · [Calendar tests](scripts/calendar_parity.py)

## Data and sources

**Storage and backups.** In device mode, the current browser stores profiles, reports and conversations. In service mode, the connected server stores them. The local preview uses `.preview/` by default. Before switching devices or clearing site data, export an encrypted backup from 个人中心 → 备份与隐私.

**References and scores.** The [library](docs/knowledge.md) contains 668 passages from 50 documents, including summaries and commentary. Check the original edition before quoting a classical text. Daily and cycle scores reflect traditional conventions and are intended for cultural study and personal reflection.

## Contributing

You can [add a calendar test or check a citation](CONTRIBUTING.md), or [report an issue](https://github.com/lamchingkwun/guoxue/issues). For security and privacy concerns, see [SECURITY.md](SECURITY.md).

Thanks to [Know-your-fate](https://github.com/tf1993614/Know-your-fate), [lunar-python](backend/tools/vendor/NOTICE-lunar-python.md), [lunar-javascript](https://github.com/6tail/lunar-javascript) and [PyMeeus](backend/tools/vendor/NOTICE-pymeeus.md). A project-wide license is pending. See the [source and license inventory](docs/licenses.md) for third-party materials.
