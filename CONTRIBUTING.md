# 参与贡献

欢迎修正文档和引文、补充边界测试、改善无障碍体验，或提交可独立复现的问题。请先看[行为准则](CODE_OF_CONDUCT.md)和[授权清单](docs/licenses.md)。目前项目级许可待确认，提交第三方代码、译文、整理稿或图片前，请说明来源、授权及可使用范围。

## 选一个小任务

| 方向 | 第一步 | 怎么验证 |
| --- | --- | --- |
| 历法 | 给晚子时、闰月或节气交接增加一对跨界的虚构日期 | 写出校对依据及使用的历法约定，检查相邻时刻 |
| 典籍 | 为一条已有切片核对书名、版本和章节 | 附可公开查验的来源及切片编号，区分原文、转述和注释 |
| 文档 | 在新环境复现一个[示例](examples/) | 记录操作系统、Python 版本和最短命令，修正实际遇到的问题 |
| 界面 | 只用键盘完成一次搜索和引文查看 | 检查焦点顺序、关闭后返回位置及手机窄屏 |

普通错误或建议可以使用 [Issue 模板](.github/ISSUE_TEMPLATE/)。发现安全漏洞或隐私问题，请通过[安全报告](SECURITY.md)联系维护者。

## 本地验证

建议使用独立虚拟环境。下列命令均在仓库根目录运行，按修改范围选择。

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux 改用 source .venv/bin/activate
```

**开发者核心及接口**

```bash
python -m pip install ".[api,mcp,test]"
python -m pytest -q tests/test_cli.py
python examples/offline.py
python examples/mcp_client.py
```

**完整服务与浏览器**

```bash
python -m pip install -r requirements.txt
python -m pytest -q tests
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

以上命令运行 `tests/` 中的项目测试。完整检查另用 Python 3.11，与[工作流](.github/workflows/ci-contracts.yml)的依赖范围保持一致。在独立环境中运行以下命令。先按平台设置 `APP_OFFLINE=true`，PowerShell 用 `$env:APP_OFFLINE='true'`，macOS 或 Linux 用 `export APP_OFFLINE=true`。

```bash
python -m pip install -r requirements-web.txt ".[api,mcp,test]" pytest-asyncio pyswisseph pydantic-settings
python -m pytest -q
npm --prefix frontend ci
python scripts/calendar_parity.py
npm --prefix frontend run build
cd frontend
npx playwright install chromium
npm run test:e2e
npm run measure
cd ..
```

浏览器测试会在回环地址 18788 端口启动隔离服务。Windows 有标准安装位置的 Chrome 时优先使用它。若项目已有其他虚拟环境，可把 `E2E_PYTHON` 设为当前 Python 可执行文件的绝对路径。截图使用合成档案，检查完成后再决定是否更新演示文件。

**典籍与检索**

编辑 [knowledge_base](knowledge_base/) 对应领域的 Markdown。保留清晰的章节、表头、引文位置和资料来源。新增资料时核对 [chunker.py](backend/rag/chunker.py) 中的书名与编号，并在 [provenance.py](backend/rag/provenance.py) 中仅采集有依据的字段。依次更新导出内容和报告，检查差异。

```bash
python scripts/export_frontend_assets.py --knowledge-only
python scripts/knowledge_quality.py --browser
python scripts/knowledge_quality.py --check --browser
```

私有笔记可使用 `suanmin search 立春 --kb <个人目录>`，无需复制进公开语料。显示为“来源待核实”的条目不应用作已完成校勘的证明。

## 提交变更

- 在单独分支完成一项可独立检查的改动。描述场景、修改前后的差异和验证命令。未验证的环境请明确写出。
- 回归测试一律使用合成数据。示例、截图与录屏不要出现真实生辰、地点、对话、账户名、访问令牌、个人文件路径或通知。
- 不提交环境文件、模型配置、数据库、缓存、原始日志或本机导出的资料。提交前检查 `git diff --cached` 和新增文件清单。
- 变更公共接口时附一份能运行的调用示例。变更历法规则时注明约定与适用范围。涉及外来内容时同时更新[授权清单](docs/licenses.md)。

## Contributing in English

Start with one reproducible issue or a small change. Good first tasks include checking one source location, adding a synthetic calendar boundary or testing keyboard navigation. Use the [issue forms](.github/ISSUE_TEMPLATE/) for public problems and the [private reporting procedure](SECURITY.md) for sensitive ones.

1. Use a clean Python 3.11 environment and Node.js 22. Set `APP_OFFLINE=true` and run the full verification commands above for changes affecting the service or browser. For an SDK-only change, install `".[api,mcp,test]"` and run `python -m pytest -q tests/test_cli.py`.
2. For translations, edit [the UI dictionary](frontend/src/utils/language.js). Preserve people’s names, quotations and raw records. For a model adapter, provide synthetic tests for partial streams, cancellation and failures without real credentials.
3. For library changes, include the edition, chapter, passage ID and distribution rights. Regenerate the export and report with the three commands above. State what a person actually checked.
4. In the pull request, describe the user impact, tests, and any unverified environments. Never include private birth records, coursework, actual conversations, keys, databases or diagnostic logs. The project-wide license is pending. See [the source inventory](docs/licenses.md).
