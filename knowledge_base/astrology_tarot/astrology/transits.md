# 行运盘 Transits

> 用途：把「当下真实天空」比对到本命盘，读出象征性的时机之窗——不是命定的未来事件，而是一段可被觉察、可被赋义的**时间框架**。

本文件是 `scripts/transit.py` 的解读规范。所有黄经均为**回归黄道 (tropical)**、以白羊 0°=0° 为起点、单位「度」、区间 `[0, 360)`。真实行星位置由脚本用内置星历 (`_astro_core.all_positions`) 算出；本文只规定「拿到经度之后」怎么读。

> ⚠ 底层约束：行运是**符号性的时机框架**，绝不是确定性的未来断言。同一相位对不同人、不同处境含义不同；文案永远写「此时容易浮现 X 主题 / 是处理 X 的窗口」，不写「X 必将发生」。

---

## 1. 定义：真实天空 vs 本命

| 概念 | 说明 |
|---|---|
| 本命盘 (natal) | 出生瞬间的星图，**固定不动**，是一生的底盘。 |
| 行运星 (transiting) | **某一真实时刻**（通常是「现在」或某目标日期）天上行星的**实际黄经**——就是当天的星历位置，**与本命盘无关**。 |
| 行运 (transit) | 把行运星叠加到本命盘上，看它与本命点构成什么关系。 |

脚本取法：`sky_at(moment)` → `all_positions(jd_ut, PLANETS)`，得到该时刻十大行星的真实黄经与日行速度。

---

## 2. 两种落点：相位命中 vs 进入宫位

这是两件**互相独立**的事，脚本分开处理，解读也要分开。

| 落点类型 | 判据 | 含义 | 脚本字段 |
|---|---|---|---|
| **行运成相位 (aspect hit)** | `angular_sep(行运星, 本命点)` 落在某相位角 ± 容许度内 | 行运星与本命行星/四轴「接触」，激活该本命点的主题 | `aspects_to_natal` |
| **行运进宫 (through house)** | 行运星黄经落入本命某宫区间 | 该本命宫代表的**生活领域**被激活（与是否成相位无关） | `transiting_planets[*].natal_house` |

- 相位命中判定用 `_aspects.find_aspects(transit_points, natal_points, ...)`，`a`=行运星、`b`=本命点，按容许度从紧到松排序。
- 进宫判定用 `_houses.house_of(行运星黄经, 本命宫头)`。
- **⚠ 本命盘无宫位时不报进宫**：若本命盘缺出生时刻/地点（无 `houses.cusps`），脚本**不报告行运落宫**，并给出警告「本命盘无宫位（缺出生时刻或地点），故不报告行运星落入的宫位。」相位命中仍照常报。

---

## 3. 分层容许度 (layered orbs)

行运看重「精确命中的时刻」，故容许度**明显小于本命盘**。脚本内置提示（`_TRANSIT_ORB_NOTE`）：

> 「行运容许度通常比本命更紧（1° 内视为事件级，3–5° 视为活跃期）。」

### 3.1 两层读法

| 层 | 容许度 | 读法 |
|---|---|---|
| **事件级 / 精确窗** | **≤ 1°**（applying 1° + separating 1°） | 命中最精确的时刻，主题最集中、最「实」 |
| **活跃期** | **≤ 3–5°** | 相位「生效中」，主题已浮现、尚未收束 |

> 容许度是**约定 (convention)** 而非推导，各家可差一倍。上表是常见共识；`transit.py` 默认走 `tight` 预设（见 §3.2），落在偏紧一侧。慢速外行星可酌情给稍宽的活跃窗。

### 3.2 脚本默认 `--orbs tight`

`transit.py` 的 `--orbs` 默认值是 **`tight`**（可选 `modern` / `traditional` / `tight`）。`tight` = `modern` 预设的固定容许度 **× 0.5**；日月另加 +2°（先加成再折半）。实算值：

| 相位 | modern 基准 | **tight (×0.5)** | 含日/月 tight |
|---|---|---|---|
| 合相 / 对分相 / 三分相 | 8° | **4°** | 5° |
| 四分相 | 7° | **3.5°** | 4.5° |
| 六分相 | 4° | **2°** | 3° |
| 梅花相 (150°) | 3° | **1.5°** | — |
| 其余小相位 (30/45/72/135/144°) | 2° | **1°** | — |

> 选用的预设名会写进输出 `orb_preset` 字段。`tight` 使「事件级 (≤1°)」判定更接近脚本默认口径。

---

## 4. 快慢分级：哪些行运重要（慢速 > 快速）

**慢速外行星 > 快速内行星**。外行星停留久、象征结构性主题；月亮/水/金太快，数小时即过，个人长期推运多忽略其行运的长期意义。

重要性大致排序：**冥王 > 海王 > 天王 > 凯龙 > 土星 > 木星 ≫ 火星 / 金 / 水 / 日 / 月**。外行星命中本命 **ASC / MC / 日 / 月** 尤为关键。

### 脚本的权重标注

`transit.py` 按**行运星（`hit["a"]`）**给每个相位命中打 `weight`：

| 集合 | 成员 | 标签 |
|---|---|---|
| `_SLOW` | **Jupiter, Saturn, Uranus, Neptune, Pluto** | **「重」** |
| 其余 | Sun, Moon, Mercury, Venus, Mars | **「轻」** |

- `weight` 只看**行运星**是谁，不看被命中的本命点。人类可读输出里每行前缀 `[重]` / `[轻]`。
- 解读时以「重」为骨架、「轻」为点缀；一个数小时即过的行运月亮四分（标「轻」）不该与行运土星合日月（标「重」）等量齐观。

---

## 5. 逆行与「三次经过 triple passage」

外行星每年逆行数月，会**三次**精确扫过同一本命度数：

```
① 顺行首次命中  →  ② 逆行回扫命中  →  ③ 再顺行第三次命中
```

| 项 | 说明 |
|---|---|
| 完整窗口 | 外行星常达 **1–3 年**（越慢的行星窗口越长） |
| 象征 | 同一主题「三访」：初遇 → 回顾/受阻 → 定案，往往是分阶段展开的长过程 |
| 检测法 | 若做事件时间表，应对每个命中检测 `signed_delta` **穿越 0 的过零点**（符号变化），而非只测单点——能自动数出该次是 1 次经过还是 3 次 |

> ⚠ 单张 `transit.py` 快照只反映**给定日期那一刻**的容许度内命中，不自动展开三次经过的时间轴。要数三次经过需在多个日期上重复求解过零点。

### 留 (station)

行星由顺转逆 / 逆转顺时near-静止（日行速度趋近 0）。此期间它停在同一度数最久，**形成的相位被视为最强**。脚本输出每颗行运星的 `speed` 与 `retrograde` 标记（`℞`）；`speed` 绝对值极小即接近「留」，该相位应加重解读。

---

## 6. 外行星回归 / 关键行运：周期与年龄

周期 = 行星恒星周期；**实际到点年龄因本命度数与行星速度浮动 ±1~2 年**（外行星轨道偏心更甚）。这些是人生阶段的**象征节律**，不是保证在该岁数发生某事。

| 事件 | 周期 (年) | 主要年龄点 | 象征主题 |
|---|---|---|---|
| **土星回归 Saturn return** | **29.42** | ~**29–30**、59、88 | 成熟 / 结构重整 / 责任落地；第二次约 59 岁 |
| 土星刑/冲（1/4 周期节点） | — | ~7、~14–15、~22 | 阶段性压力测试 |
| **木星回归 Jupiter return** | **11.86** | ~**12、24、36、48、60**（71/83/95 稍后） | 扩张 / 机会周期 |
| **天王对分 Uranus opposition** | 周期 83.75；**对分=半程** | ~**42**（「中年」重估） | 突破 / 重新校准自我 |
| 天王上弦刑 / 下弦刑 | — | ~**21** / ~**63** | 觉醒 / 晚年重整 |
| **凯龙回归 Chiron return** | **50.42** | ~**50–51**（少数活到 ~101 见二次） | 「受伤的疗愈者」总账；窗口约 12–18 月、3 次命中 |
| **海王四分海王 Neptune square** | 163.72 | ~**39–42**（轨道偏心致振荡） | 理想的重估 / 灵性转向 |
| **冥王四分冥王 Pluto square** | 248.6 | **约 36–90（轨道极偏心，个体差异极大）** | 权力 / 深层转化，年龄极不固定 |

### 求解法（供事件表用）

| 事件 | 求解 |
|---|---|
| 回归类（土/木/凯龙…） | 求 JD 使 `angular_sep(行运星(JD), 本命同名星) = 0`（含 3 次命中） |
| 对分类（天王对分等） | 求 JD 使 `signed_delta = 180°` |
| 换算年龄 | `age = (JD_命中 − 本命JD) / 365.2422` |

> `transit.py` 本身是**单日期快照**工具，不内建上述扫描；上表供把某人年龄映到「当前处于哪个外行星节点」时参照。

---

## 7. 脚本调用与输出速览

```bash
python3 transit.py --natal natal.json --date 2026-07-10
python3 transit.py --natal natal.json --date 2026-07-10 --time 09:00 --tz Asia/Shanghai
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `--natal` | 必填 | `natal_chart.py --json` 的输出文件 |
| `--date` | 必填 | 行运日期 `YYYY-MM-DD` |
| `--time` | 当地 12:00 | 不给时按 12:00，并警告「月亮行运精度受此限制」 |
| `--tz` | UTC | IANA 时区名（如 `Asia/Shanghai`） |
| `--orbs` | **`tight`** | `modern` / `traditional` / `tight` |
| `--no-minor` | 关 | 关掉小相位 |

输出关键字段：`transiting_planets`（各星黄经、`natal_house`、`retrograde`、`speed`）、`aspects_to_natal`（含 `weight` 重/轻、`orb`、`phase` 入相位/出相位）、`warnings`。

> **月亮精度**：不给 `--time` 时按 12:00 估算，行运月亮（日行 ~13°）在一天内可移动十余度，其命中仅供参考——脚本会主动警告。

---

## 参考来源

- Forrest Astrology — Planetary Cycles of the Biopsychic Script（土 29.42 / 木 11.86 / 天 83.75 / 凯龙 50.42 / 海 163.72 / 冥 248.6 年及年龄点）: https://www.forrestastrology.com/blogs/astrology/planetary-cycles-of-the-biopsychic-script
- astro.com Astrowiki — Transit: https://www.astro.com/astrowiki/en/Transit
- Astrotheme — Astrological Aspects, Their Orb and Meaning（相位/容许度表、日月加成）: https://www.astrotheme.com/astrology_aspects.php
- Ruby Slipper Astrology — General Guide for Interpreting Transits（applying/separating、triple passage、留 station）: https://rubyslipper.ca/ruby-slipper-astrology/2012/05/general-guide-for-interpreting-transits-to-your-chart
- Augurine — Life-Stage Transits / Uranus / Chiron Return calculators: https://www.augurine.com/tools/transits-by-age-calculator
- Patchwork Soul — Aspects & Orbs（行运 orb 收紧）: https://www.patchworksoul.life/astrology-blog/aspects-orbs
