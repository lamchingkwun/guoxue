# 国学命理智能体 · 黄历宜忌推算与典籍解读助手

> 《大模型原理与应用》课程综合实验项目（05 组：高鹏、杜诺文、林楨官、陈妙儿）  
> 基于开源项目 [`tf1993614/Know-your-fate`](https://github.com/tf1993614/Know-your-fate) 重构升级，服务范围严格限定于**民俗文化学习与自我反思**，非科学预测，不提供医疗、投资或法律决策依据。

---

## 一、相对基准项目的核心改进

在复用 `Know-your-fate` 离线 vendored 数术底座（`lunar-python`、`PyMeeus`）、黄历/占星/塔罗参考语料与 Vue 3 前端抽牌组件的基础上，本项目围绕课程《综合实验》要求完成了六大架构升级：

1. **Python 六步工作流编排（取代 Node 透传自由循环）**：通过 `backend/orchestrator/pipeline.py` 实现「1.核对信息 → 2.安排步骤 → 3.按规则计算 → 4.检索资料 → 5.核验解读 → 6.生成回复」，Web 服务与 120 题评测共用同一套引擎。
2. **领域本体与硬护栏（`backend/ontology/`）**：统一 `BirthProfile / BaziFact / AstroFact / AlmanacFact / CitationChunk` 实体契约，强制「先本命盘后行运」前置条件，双层拦截医疗/投资/法律越界请求及提示注入攻击。
3. **查询与模拟写入严格分离（6 只读 + 3 模拟写入）**：
   - **6 项只读工具**：八字排盘（补齐农历/闰月、真太阳时经度参考、早晚子时）、占星排盘（新增内置离线城市库 `cities.json` + 极圈整宫降级）、大运与行运（补齐 `lunar-python` 顺逆大运与流年，内存态传参无 `/tmp` 依赖）、黄历择日（固化本命冲突机械核查 + 天气独立超时降级）、塔罗抽牌（黄金黎明对应桥）、分库混合检索。
   - **3 项模拟写入工具**：已存命盘（`profiles`）、占卜记录（`divination_records`）、择日提醒（`almanac_reminders`），全部写入本地 SQLite 测试库并标注「模拟」，经服务端二次确认令牌（`confirmation_token`）与幂等键防重复落单，**彻底阻断未授权写入**。
4. **四大领域库与按体系分库混合检索（`knowledge_base/` & `backend/rag/`）**：扩充《穷通宝典》等九部传统八字原典，按书目章节切分共 646 条带唯一 `chunk_id` 的语料，分库隔离执行 `BM25(jieba) + 语义向量 + RRF` 混合检索并带资料不足阈值判定。
5. **三栏国风 Web 交互入口（`frontend/`）**：对齐开题原型图 5.1，包含左侧导航与本地模拟测试库实时面板、中部对话与写入前二次确认卡片及复用塔罗抽牌台、右侧已记住命盘状态与六步执行轨迹。
6. **120 题评测集与四组对照消融流水线（`eval/`）**：50 题结题冻结测试集（带 SHA-256 校验，覆盖常规 20 / 困难 10 / 证据不足 10 / 提示注入 5 / 工具异常 5；八字 16 / 占星 12 / 黄历 12 / 跨体系 10；单轮 28 / 多轮 22）+ 30 题开发调试 + 40 题专项压测，一键运行四组对照并按 35 分细则自动核算。

---

## 二、快速启动（Windows / Linux / macOS）

### 1. 环境准备
- **Python 3.10+**（项目锁定依赖见 `requirements.txt`，含 Windows 所需 `tzdata`）
- **Node.js 18.18+**（用于前端构建或开发热重载）

### 2. 配置模型接口（自动沿用 Codex 或手动 `.env`）
- **默认自动沿用本机 Codex 配置**：当 `.env` 中未单独设置 `LLM_API_KEY` 且 `LLM_INHERIT_CODEX=true`（默认）时，后端在启动时自动读取本机 `~/.codex/config.toml`（`base_url`、`model`、`wire_api`）与 `~/.codex/auth.json`（`OPENAI_API_KEY`），兼容 `/v1/responses`（SSE/JSON）与 `/v1/chat/completions` 两种协议，**密钥不落盘到仓库**。
- **独立配置（他机无 Codex 时）**：
```powershell
Copy-Item .env.example .env
# 在 .env 中填入任意 OpenAI 兼容端点（如 DeepSeek / 通义千问 / 硅基流动）的 LLM_BASE_URL、LLM_API_KEY、LLM_MODEL
# 若本机既无 Codex 也未配置 LLM_API_KEY，系统自动启用内置离线确定性引擎
```
> **安全说明**：`.env` 与 `backend/config/providers.json` 均已加入 `.gitignore`，API Key 绝不会下发到浏览器。

### 3. 一键启动（Windows PowerShell）
```powershell
.\scripts\start_dev.ps1
```
启动后在浏览器访问：<http://127.0.0.1:8788>

### 4. 手动分步启动（开发调试双终端）
```powershell
# 终端 1：后端 FastAPI (:8788)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\build_index.py
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8788 --reload

# 终端 2：前端 Vite (:5173，自动代理 /api 与 /ws 到 :8788)
cd frontend
npm install
npm run dev
```

---

## 三、测试与 120 题四组消融评测复现

### 1. 运行单元与集成测试
```powershell
# 后端全量测试（历法极值、占星降级、混合检索隔离、越界与写入安全闸门、答前核验、FastAPI 端到端）
.\.venv\Scripts\python.exe -m pytest -v tests/test_core.py

# 前端测试与生产构建
cd frontend
npm test
npm run build
```

### 2. 运行结题冻结 50 题四组对照消融与 35 分核算
```powershell
# 运行 4 组方案（pure_llm / no_calc_tools / no_ontology_rag / full_agent），自动校验 frozen_50.sha256
.\.venv\Scripts\python.exe eval\runner.py --dataset eval\datasets\frozen_50.jsonl

# 按课程 35 分细则汇总并生成 eval/reports/eval_summary.md & eval_summary.json
.\.venv\Scripts\python.exe eval\scorer.py

# 自动归纳失败样本并生成 eval/reports/failure_analysis.md
.\.venv\Scripts\python.exe eval\analyze_failures.py

# 运行 30 道开发调试题与 40 道专项压测题
.\.venv\Scripts\python.exe eval\runner.py --dataset eval\datasets\dev_30.jsonl --modes full_agent
.\.venv\Scripts\python.exe eval\runner.py --dataset eval\datasets\stress_40.jsonl --modes full_agent
```

---

## 四、目录结构与四人分工映射

| 模块路径 | 职责说明 | 负责成员 |
|---|---|---|
| `knowledge_base/`、`eval/datasets/`、`backend/ontology/rules.py` | 九部八字典籍/黄历/占星语料整理、边界与拒答规则、120 题库构建与冻结 | **高鹏**（数据与需求） |
| `backend/rag/`、`backend/llm/`、`backend/orchestrator/verifier.py`、`backend/ontology/guardrails.py` | 大模型适配、分库混合检索、答前核验与单次自修、越界与提示注入检查 | **杜诺文**（检索与模型） |
| `backend/tools/`、`backend/orchestrator/{pipeline,planner,state}.py`、`backend/storage/mock_db.py`、`backend/main.py`、`frontend/` | 6+3 工具层、多轮状态与二次确认写库、异常降级、六步编排与三栏 Web 联调 | **林楨官**（工具与编排） |
| `eval/{runner,scorer,analyze_failures}.py`、`backend/storage/trace_logger.py`、`deliverables/` | 逐题日志与用量记录、4 组对照消融与 70 题压测、失败分析与三大交付包 | **陈妙儿**（评测与交付） |

---

## 五、公网部署指南（GitHub Pages + 云端后端一键上线）

由于本项目包含 Python FastAPI 后端（八字/紫微/占星历表推算、720 条知识库混合检索，以及服务端安全保管 DeepSeek API Key），**GitHub Pages 仅托管静态前端页面**，推荐以下两种零门槛公网发布方式：

### 方式 A：Render / Hugging Face Spaces 一体化云端部署（推荐，直接获得单个公网 HTTPS 网址）
1. 将本仓库推送至 GitHub（`.env` 与 `providers.json` 已加入 `.gitignore`，密钥绝不会入库）。
2. 在 **Render**（选择 New → Blueprint，自动识别根目录 `render.yaml`）或 **Hugging Face Spaces**（选择 Docker SDK）绑定本仓库。
3. 在云平台环境变量中填入 `LLM_API_KEY`（DeepSeek API Key），其余变量（`LLM_BASE_URL=https://api.deepseek.com`、`LLM_MODEL=deepseek-flash`、`LLM_MAX_TOKENS=200000`）已在 `Dockerfile` / `render.yaml` 预置。
4. 构建完成后直接获得永久公网网址（例如 `https://guoxue-suanmin-agent.onrender.com`），支持按浏览器 `X-Client-Id` 自动隔离多访客个人档案与历史对话。

### 方式 B：联动 GitHub Pages（`https://lamchingkwun.github.io/guoxue/`）
1. 在 GitHub 仓库进入 **Settings → Pages**，将 Build and deployment 的 Source 设为 **GitHub Actions**（本仓库已内置 `.github/workflows/deploy-pages.yml`）。
2. 在仓库 **Settings → Secrets and variables → Actions → Variables** 新增变量 `VITE_API_BASE`，填入方式 A 获得的云端后端域名（例如 `https://guoxue-suanmin-agent.onrender.com`，末尾不带 `/`），重新运行 workflow 即可让 `https://lamchingkwun.github.io/guoxue/` 完整连接云端排盘与 DeepSeek AI。
3. 访客也可以直接在 GitHub Pages 页面的「模型设置 → 后端 API 地址」填入任意自建后端域名即时联接。

---

## 六、开源致谢与许可

- 本项目在 [`tf1993614/Know-your-fate`](https://github.com/tf1993614/Know-your-fate)（MIT，详见 `LICENSE-Know-your-fate`）基础上重构改进。
- 随仓分发的第三方数术计算库 `lunar-python`（MIT）与 `PyMeeus`（LGPL-3.0）完整保留其原许可证说明，详见 `backend/tools/vendor/NOTICE-lunar-python.md` 与 `backend/tools/vendor/NOTICE-pymeeus.md`。
- 本系统输出仅供传统文化学习、民俗知识参考与自我反思，非科学预测。
