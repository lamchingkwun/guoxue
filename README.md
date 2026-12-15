<div align="center">

# 国学命理 · SuanminAgent

在自己的电脑上排八字、推大运、查典籍

[本机运行](#本机运行)　·　[操作演示](docs/media/walkthrough.gif)　·　[开发文档](docs/developers.md)　·　[English](README_EN.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/night.webp">
  <img src="docs/media/home-1366.png" alt="四柱排盘首页，左侧是节气轮，右侧可填写出生日期和时辰" width="100%">
</picture>

</div>

## 只差一分钟，为什么八字变了？

在首页输入 **2024 年 2 月 4 日**，分别用北京时间 16:27 和 16:28 排两次盘。

| 出生时间 | 年柱 | 月柱 | 日柱 | 时柱 |
| :--- | :---: | :---: | :---: | :---: |
| 16:27 | 癸卯 | 乙丑 | 戊戌 | 庚申 |
| 16:28 | **甲辰** | **丙寅** | 戊戌 | 庚申 |

这两次排盘恰好跨过了立春。按这里采用的四柱排法，立春既是新一年的起点，也是寅月的开始，所以年柱和月柱同时换了，日柱和时柱还在原位。

如果只知道生日，时辰可以留空。遇到交节日，记得留意盘上的提示，同一天出生的人也可能排出不同的年月柱。

## 拿到命盘以后

想弄懂「日主」或「十神」，点 **查阅依据** 就能读到相关段落。还想问得更具体，可以点 **继续提问**，把问题改成自己的说法再发出去。比如「同样是戊土，遇到甲木和乙木，十神为什么不同？」

保存档案并补全出生时辰和性别后，打开 **大运流年**，沿着曲线选中任意十年，就能逐年、逐月往下看。**全景报告** 把同一条大运曲线、五行分布和一年十二个月的变化放在一起，方便日后重读。

<p align="center">
  <img src="docs/media/home-390.png" width="31%" alt="手机上的节气轮与排盘表单">
  <img src="docs/media/result-390.png" width="31%" alt="高亮日柱的四柱结果">
  <img src="docs/media/reader-390.png" width="31%" alt="典籍目录与引文">
</p>

## 本机运行

排盘和查资料无需账号或 API Key。装好 Python 3.11 或 3.12、Node.js 22 和 npm 后，在终端中获取项目，建议用独立的 [Python 虚拟环境](docs/deployment.md#从源码启动预览)安装依赖。

```bash
git clone https://github.com/lamchingkwun/guoxue.git
cd guoxue
python -m pip install -r requirements-web.txt
python scripts/preview.py --build
```

浏览器打开 **[127.0.0.1:8796](http://127.0.0.1:8796/)**，点「先看示例」就能试用。以后启动运行 `python scripts/preview.py` 即可，改过前端再加 `--build`。

<details>
<summary>用 Docker 启动</summary>

在仓库根目录运行 `docker compose up --build`，然后访问 [127.0.0.1:7860](http://127.0.0.1:7860/)。容器将记录保存在命名卷中，详见[本机部署与备份](docs/deployment.md)。

</details>

<details>
<summary>接入自己的 AI 模型</summary>

将 [`.env.example`](.env.example) 复制为项目根目录的 `.env`，填写 `LLM_BASE_URL`、`LLM_MODEL` 和 `LLM_API_KEY`。先停止原来的预览服务，再运行 `python scripts/preview.py --online`。

默认预览关闭服务端在线模型。使用远程模型时，服务商会收到问题和相关上下文，可能产生费用。浏览器直连由你在设置里独立开启。

</details>

<details>
<summary>只用命令行或接入自己的程序</summary>

```bash
python -m pip install .
suanmin bazi 2024-02-04 --time 16:27
suanmin bazi 2024-02-04 --time 16:28
suanmin search 立春 --limit 1
```

[Python](examples/offline.py) · [JavaScript](examples/offline.mjs) · [Notebook](examples/calendar.ipynb) · [REST / MCP](docs/developers.md)

</details>

## 数据与出处

选择 **仅在此设备保存**，档案、报告和对话会留在当前浏览器。使用本机预览服务保存的记录则放在 `.preview/` 目录。两边的记录分开保存，换设备或清理浏览器前，可以在 **个人中心 → 备份与隐私** 导出加密备份。

资料库收录了 **50 篇整理稿，分为 668 个片段**。引文编号能定位到整理稿中的章节，例如 `BZ-GZSS-001` 对应《干支十神与刑冲合害汇编》的参考表。整理稿包含转述和注释，引用古籍原文时请核对版本。大运评分按传统规则计算，供文化学习和个人参考。

[知识库与校勘](docs/knowledge.md)　·　[历法对照](scripts/calendar_parity.py)　·　[参与贡献](CONTRIBUTING.md)　·　[反馈问题](https://github.com/lamchingkwun/guoxue/issues)　·　[安全与隐私](SECURITY.md)

感谢 [Know-your-fate](https://github.com/tf1993614/Know-your-fate)、[lunar-python](backend/tools/vendor/NOTICE-lunar-python.md)、[lunar-javascript](https://github.com/6tail/lunar-javascript) 与 [PyMeeus](backend/tools/vendor/NOTICE-pymeeus.md)。项目级许可证待确认，第三方代码和素材的许可见[来源清单](docs/licenses.md)。
