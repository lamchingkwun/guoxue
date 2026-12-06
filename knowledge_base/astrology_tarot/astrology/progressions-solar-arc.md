# 次限推运 + 太阳弧正向推运 Secondary Progressions & Solar Arc Directions

> 用途：用「一天=一年」把本命盘向前推进，读出象征性的人生时机——两套技法共用一个纪元，故同一

出生后**第 N 天**的真实星图 = 生命**第 N 年**的推运星图。历法规则：

- 拿到 `progressed_jd` 后，用 `all_positions(prog_jd, PLANETS)` 取**所有行星**的推运黄经。
- 含小时的精确写法等价于 `progressed_datetime = natal_datetime + timedelta(days=age_years)`；小数部分 × 24 = 需前进的小时数。**次限月亮与四轴对这个小时高度敏感**。

> ⚠ 年长约定分歧（属约定，无单一权威）：`365.2422`（回归年，历法规则、最常见）／ `365.25`（儒略年）／「用当事人真实生日到生日的间隔」。差异极小；`solar_arc.py` 固定用 `TROPICAL_YEAR_DAYS = 365.2422` 并注释。

---

## 2. 次限行星速度速查

| 推运点 | 每年约走 | 绕黄道一周 | 过一星座/宫 | 备注 |
|---|---|---|---|---|
| **次限太阳 prog Sun** | **≈ 1°**（0.953°–1.019°，均 0.9856°） | ~360 年 | ~30 年 | 随生日季节浮动；其相对本命太阳的弧 = 太阳弧（§3） |
| **次限月亮 prog Moon** | **≈ 13°**（真实日行 12–14°，约每月 1°） | **27.3–28 年** | **2.3–2.5 年** | 推运中最快、最常用，追踪「当前情绪焦点在哪一宫」 |
| **次限月相 prog lunation** | 一个新月→下一新月循环 | **≈ 29.5 年** | 八相位阶段各 ~3.7 年 | 完整「启动→高峰→收束」人生周期 |

> ⚠ 次限月相周期各源在 **27–30 年**间略有出入（会合月 day-for-year 约 29.5 年最常引）。照实标出，勿硬定单值。

- 常规推演中的 字段给出这十颗**次限行星**的黄经、星座、`retrograde`。
- 次限太阳/月亮**换星座或换宫**时，常对应人生基调 / 情绪焦点的转变。

---

## 3. 太阳弧：核心公式与两个刚性约定

### 3.1 弧的取法（向前取值，**不可用最短弧**）

- **为什么向前 (`norm360`) 而非最短弧 (`signed_delta`)**：太阳只会前进，弧随年龄单调增大；**年龄 > 180 岁时最短弧会反向（变负）**，把推运方向算反。历法规则：`the Sun only ever advances, and at age > 180 a shortest-arc would silently run backwards`。
- **近似**：因太阳 ~1°/年，`arc ≈ 年龄（度）`；但真实弧随本命太阳周年速度在 ~0.95°–1.02°/年浮动，**不能用整年龄硬替代**，仍由次限太阳精确算。历法规则 `solar_arc_deg` 与 `arc_note`。
- **directed(x) = natal(x) + arc** 加到本命每一点，逐点对本命判相位（`find_aspects(directed, natal, preset="modern")`，再筛 `orb ≤ orb`）。

### 3.2 惯例：容许度与相位类型

| 项 | 约定 | 备注 |
|---|---|---|
| 容许度 | **1°**（覆盖约 2 年：applying 1 年 + separating 1 年） | Noel Tyl 用 1°；从紧者用 **0.5°（30′）**。属约定 |
| 相位 | 惯例**只读主相位**（尤重合相 0° / 四分 90° / 对分 180°） | 软相位在如此紧 orb 下事件性弱。；TwoWander 亦用软相位——分歧 |

历法规则 `aspect_convention`：「太阳弧惯例只读主相位（尤重合相/四分/对分），容许度 1° 以内；小相位默认不计。」

## 4. 次限 MC / ASC：五种流派（切勿静默选一）

本命四轴由**恒星时 (ARMC/RAMC) + 出生纬度**导出。**次限推运时「四轴该怎么动」有数个互不兼容的流派**，无定论。下表全数列出并注明采用者：

| 方法 | 公式 | 角度年速 | 主要采用者 |
|---|---|---|---|
| **① Solar Arc in Longitude（真太阳弧·黄经）** ★最常用 | `prog_MC = natal_MC + solar_arc`（`solar_arc = 次限太阳 − 本命太阳`），ASC 同加此弧或由 prog_MC 反推 | ~1°/年 | 多数教材、Forrest、Clairvision 列「最常用」 |
| **② Naibod in Longitude（均太阳弧·黄经）** | `prog_MC = natal_MC + age_years × 0.98564733°` | ~0.9856°/年 | 与①几乎相同；忽略太阳真实速度 |
| **③ True Solar Arc in RA（真太阳弧·赤经）** | 赤经里取弧：`prog_MC_RA = natal_MC_RA + (次限太阳_RA − 本命太阳_RA)`，再转黄经 | ~1°/年 | Clairvision 列第二常用 |
| **④ Naibod in RA（=ARMC 加 3m56.5s/天）** | `prog_ARMC = natal_ARMC + age_years × 3m56.5s`（= age × 0.9856° 赤经），再由 ARMC+纬度导 MC/ASC | ~1°/年 | **astro.com 次限盘默认**：「恒星时 ARMC 每天进 3m56s」 |
| **⑤ Quotidian（ARMC 361°/天，真实日行）** McAfee | 取 `progressed_datetime` 在**出生地**的真实恒星时 → ARMC → MC/ASC。一「日」地球转 ≈ 360.99°，故四轴**每年扫全黄道一圈**，对出生小时极敏感 | 全圈/年 | Kannon McAfee 力主（斥 Naibod「不合物理」）；含 Q1/Q2/mean-quotidian 亚种 |

### 关键区别

- **①②③④ 属「慢角度」派**：四轴每年仅移 ~1°，长年停在本命附近。
- **⑤ 属「日行 / quotidian」派**：四轴每**年**走完整圈，命中密集但对出生时间误差极敏感。二者结果**完全不同**。

### Naibod 常数

| 量 | 值 | 用途 |
|---|---|---|
| Naibod key（太阳平均日行度） | **0.98564733°/天 ≈ 59′08.33″** | ②④ 的均太阳弧 |
| 折算赤经时间 | **≈ 3m56.5s/天**（1° 赤经 = 4 min 时间） | ④ astro.com 推进 ARMC 的步长 |

> ⚠ **Q1 / Q2 quotidian 亚种的逐变体精确公式未能从一手权威取得**——它们是 quotidian 家族内部对「用哪一刻的恒星时 / 是否取平均」的不同约定，细节 `⚠ 待核实`，照实标出，不臆造公式。

## 5. 次限盘容许度

| 组合 | 常见容许度 | 备注 |
|---|---|---|
| progressed → natal | **1°**（含 applying/separating 各约 1 年） | 有用到 **30′** 者 |
| progressed → progressed | 同上，很紧 | 日月参与可略放宽 |

> ⚠ 次限盘容许度**无统一标准，属约定**。照实标出。

---

## 6. 与次限的区别（为何太阳弧另有价值）

| | 次限推运 | 太阳弧 |
|---|---|---|
| 每颗点 | 按各自真实速度独立走 | 全盘同一个弧平移 |
| 盘形 | 「变形」（月亮快、外行星几乎不动） | 「不变形」，本命相位结构原样保留 |
| 外行星与四轴 | 几乎不动，很少精确命中 | **也每年动约 1°**，从而定期精确击中本命点 |
| 择时价值 | 追踪情绪/焦点节律（尤其次限月亮） | 定期命中 → 显著人生节点的择时工具 |

---

## 7. 太阳弧的其它弧变体

| 变体 | 取法 |
|---|---|
| Naibod arc | 用均太阳弧 `age_years × 0.98564733°` 取代真太阳弧（§4 之②的整盘版） |
| Solar arc in RA | 在赤经里取太阳弧再转黄经 |
| 上升弧 (Ascendant arc) 等 | 以其它「时间钥匙 key」取代太阳弧的少见变体 |

> ⚠ 各家对上升弧等变体定义**不统一**，未坐实单一公式，`⚠ 待核实`。。

---

## 参考来源

**次限推运 / 次限角度方法**
- Cafe Astrology — Secondary Progressions: https://cafeastrology.com/secondaryprogressions.html
- Forrest Astrology — How to Calculate Progressed Angles（Solar Arc / Naibod 59′08″）: https://www.forrestastrology.com/blogs/astrology/how-to-calculate-progressed-angles
- AstroConnexions — Progressions and Directions（Solar Arc in Long / Secondary in RA）: https://astroconnexions.com/knowledgebase/progressions-and-directions/
- Kannon McAfee — Throw out your old progressed charts（Quotidian / ARMC 361°每日 vs Naibod）: https://kannonmcafee.wordpress.com/2019/02/08/throw-out-your-old-progressed-charts-and-start-over/
- Astrology Geeks — Progressed Chart Calculator（day-for-a-year 日期换算）: https://astrologygeeks.com/calculators/progressed-chart
- Kepler College — An Introduction to Secondary Progressions（1 天=1 年）: https://library.keplercollege.org/into-secondary-prog/
- astro.com Astrowiki — Secondary Progression（ARMC 每天 3m56s / Naibod）: https://www.astro.com/astrowiki/en/Secondary_Progression
- Clairvision — Progression methods（Naibod / True Solar Arc in Long & RA、最常用排序）: http://astrology.clairvision.org/static/astrologymanual/Progression_methods.html
- iPhemeris — Progression Types & Settings Explained: https://iphemeris.com/blog/document/progression-types-and-settings-explained/
- Wikipedia — Astrological progression: https://en.wikipedia.org/wiki/Astrological_progression

**太阳弧正向推运**
- Two Wander — How to Use Solar Arcs（弧=次限日−本命日、加到全盘、1°/年、orb 1°）: https://www.twowander.com/blog/how-to-use-solar-arcs-in-astrology
- Alabe (Astrolabe) — What is Solar Arc: https://www.alabe.com/solararc.html
- Hniizato — Solar Arc vs Secondary Progression: https://hniizato.com/solar-arc-vs-secondary-progression/
- Hniizato — Solar Arc Interpretation（orb 0.5° / Noel Tyl 1°、仅硬相位）: https://hniizato.com/solar-arc-interpretation/
