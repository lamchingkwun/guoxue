<div align="center">

# Tianshu Pavilion · 天枢阁

Explore the Four Pillars, ten-year cycles and Chinese reference texts on your own computer

[Run locally](#run-locally) · [Walkthrough](docs/media/walkthrough.gif) · [Developer guide](docs/developers.md) · [简体中文](README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/night.webp">
  <img src="docs/media/home-1366.png" alt="Seasonal dial and birth date form" width="100%">
</picture>

</div>

## What can change in one minute?

Try February 4, 2024 twice, first at 16:27 Beijing time and then at 16:28.

| Time | Year | Month | Day | Hour |
| :--- | :---: | :---: | :---: | :---: |
| 16:27 | 癸卯 | 乙丑 | 戊戌 | 庚申 |
| 16:28 | **甲辰** | **丙寅** | 戊戌 | 庚申 |

The two readings straddle *Lichun*, the beginning of spring. In the calendar convention used here, that instant starts both the new year and the month of the Tiger. The year and month pillars change together while the day and hour pillars stay the same.

If you only know the date, leave the time blank. The chart will show three pillars. On days when a solar term changes, the time can affect the year or month pillar too.

## Chat and data

In device mode, profiles, reports and conversations stay in the current browser. In service mode, the connected server stores the records. Export an encrypted backup before clearing site data. Home page share cards carry the element and theme without the birth date or time.

Chat can look up local passages or use an optional language model. Online models receive the question and the context needed for the reply. See the [deployment guide](docs/deployment.md) to run the service or configure your own model. Some studio text and the reference library are in Chinese.

## Run locally

With Python 3.11 or 3.12 in a virtual environment and Node.js 22, clone the repository and launch the preview. No account or API key is needed to draw a chart or search the library.

```bash
git clone https://github.com/lamchingkwun/guoxue.git
cd guoxue
python -m pip install -r requirements-web.txt
python scripts/preview.py --build
```

Open [127.0.0.1:8796](http://127.0.0.1:8796/). The preview starts with the server-side model turned off. Use `python scripts/preview.py --online` to load your `.env` model configuration. For Docker, run `docker compose up --build` and open [127.0.0.1:7860](http://127.0.0.1:7860/).

For chart calculations and reference lookup alone, install the command-line tools.

```bash
python -m pip install .
suanmin bazi 2024-02-04 --time 16:27
suanmin bazi 2024-02-04 --time 16:28
suanmin search 立春 --limit 1
```

[Python and JavaScript examples](examples/) · [REST, MCP and custom libraries](docs/developers.md)

## Sources and contributions

The [reference library](docs/knowledge.md) contains 668 passages from 50 documents, including summaries and commentary. Follow the citation to the local notes, then check the edition if you need the original wording. Cycle scores express the project's traditional reading rules and cannot predict real-world outcomes.

See [Contributing](CONTRIBUTING.md) for ways to improve charts, citations and usability. To flag a vulnerability or a privacy issue, see [Report a security issue](SECURITY.md).

Thanks to [Know-your-fate](https://github.com/tf1993614/Know-your-fate), [lunar-python](backend/tools/vendor/NOTICE-lunar-python.md), [lunar-javascript](https://github.com/6tail/lunar-javascript) and [PyMeeus](backend/tools/vendor/NOTICE-pymeeus.md). A project-wide license is pending. See the [source and license inventory](docs/licenses.md) for third-party material.
