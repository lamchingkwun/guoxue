# 比较盘 + 组合盘 + Davison Synastry / Composite / Davison

> 用途：把两个人的星盘读在一起——比较盘看跨盘接触、组合盘取中点、Davison 起真实关系盘。所得是关系动力的**象征图景**，不是关系结局的断言。

本文件是 `scripts/synastry.py` 的解读规范。黄经均为回归黄道、`[0,360)`。

> ⚠ 底层约束：合盘描述**吸引力与动力的象征模式**，不预言在一起与否、好坏成败。文案写「两人间容易形成 X 张力/共鸣」，不写「你们注定 X」。

---

## 0. 圆周中点数学（组合盘的地基）

黄经是模 360° 的圆周量。两点中点**必须走最短弧 (shorter arc)**，否则跨 0° 时会错整整 180°。脚本 `circular_midpoint`：

```python
def signed_delta(a, b):        # 最短带符号差 a-b ∈ (-180, 180]
    return (a - b + 180.0) % 360.0 - 180.0
def circular_midpoint(a, b):   # 近中点(短弧中点)
    return norm360(a + signed_delta(b, a) / 2.0)   # 从 a 出发, 走 a→b 最短弧的一半
# 远中点 = 近中点 + 180°
```

**绝不要直接 `(a+b)/2`**——它在跨 0° 时落到远中点。

---

## 1. 比较盘 Synastry

### 1.1 定义

把两人各自的本命盘**互相叠加**（不新起一张盘），看：

| 内容 | 判据 | 脚本字段 |
|---|---|---|
| **跨盘相位 inter-aspects** | `angular_sep(A的点, B的点)` 落在相位角 ± 容许度内 | `cross_aspects`（`a`=A的点、`b`=B的点） |
| **A 的行星落入 B 的宫位** | 用 B 的宫头判 A 每颗行星落哪一宫 | `a_planets_in_b_houses` |
| **B 的行星落入 A 的宫位** | 反过来 | `b_planets_in_a_houses` |

- 跨盘相位用 `find_aspects(A, B)`（含 `include_angles=True`，故 ASC/MC 参与），两盘所有点对所有点。角距对称，但**落宫不对称**（见 §1.4）。

### 1.2 重要组合（权重最高的接触）

| 接触 | 含义 |
|---|---|
| **Sun–Moon 日月** | 核心自我 vs 情感需求相合；合/拱 = 一见如故的相互认可 |
| **Venus–Mars 金火** | 浪漫 / 性吸引的**首要指标**，合相最强 |
| **上升轴接触** | 一方行星合对方 ASC/DSC，或日月合对方上升 → 即时吸引与「被看见」感 |
| **Saturn 相位** | 稳定 / 承诺 / 长久，**双面**：也带压抑、责任、限制（土星合日月金常见于长期关系，亦可能沉重） |
| 外行星（天/海/冥）接触对方个人行星 | 强烈但带强迫 / 理想化 / 权力动力 |

### 1.3 合盘容许度（比本命紧）

| 相位 | 常见合盘容许度 |
|---|---|
| 合 / 冲 | **6–8°**（日月参与可到 8–10°） |
| 刑 / 拱 | **4–6°** |
| 六分 | ~4° |
| 日/月额外加成 | 常 +1°~2°（极紧派写 +6′、Sun–Moon +12′） |

> 合盘接触繁多，orbs 应显著紧于本命。脚本默认预设 **`tight`**（`_DEFAULT_PRESET = "tight"`，= modern × 0.5，日月加成后再折半）。
> ⚠ 日/月的额外 orb 加成**流派差异大，属约定**，无单一权威。

### 1.4 落宫不对称——两个方向都要看

用 **B 的宫位系统**判 A 每颗行星落哪一宫 → A 在 B 生活的哪个领域「注入能量」。**A 落 B 的宫 与 B 落 A 的宫是两套完全不同的结果，都要输出**。脚本分别给 `a_planets_in_b_houses` 与 `b_planets_in_a_houses`；某方无宫位（缺出生时刻/地点）则该方向不报并警告。

---

## 2. 组合盘 / 中点盘 Composite

### 2.1 定义

不是真实存在过的星图——**取两盘每颗同名行星黄经的圆周中点**，拼出一张「关系本身」的虚拟盘。

```python
composite_lon[planet] = circular_midpoint(A_lon[planet], B_lon[planet])   # 必须短弧
```

### 2.2 跨 0° 陷阱（工作示例）

| a | b | 朴素 `(a+b)/2` | **正确近中点** | 说明 |
|---|---|---|---|---|
| **350°** | **10°** | 180°（**错**！） | **0°** | 两点相距仅 **20°**，取短弧，中点是白羊 0°，不是天秤 0° |
| 10° | 350° | 180°（错） | 0° | 与顺序无关 |
| **5° 天秤 (185°)** | **5° 狮子 (125°)** | 155° | **155° = 5° 处女** | 经典教材例：两日相距 60°，中点落正中（此例无环绕，两法恰同） |
| 100° | 200° | 150° | 150° | 无环绕，两法一致 |

- 350° 与 10° 之所以中点是 0° 而非 180°：**两点相距 20°（短弧），其一半 10° 从 350° 前进即到 0°（=360°）**。直接平均得 180° 是绕了远弧、错到远中点。
- 5° 天秤 = 185°、5° 狮子 = 125°，`circular_midpoint(185,125) = 155° = 5° 处女`——符合「两日在黄道上相隔 60°、中点落正中」的直觉。

### 2.3 恰好相距 180° 的简并情形

两点正好对分时，短弧**未定义**，两个中点（相差 180°）**同样近、等价**。脚本显式检测并告警：

```python
if abs(angular_sep(lon_a, lon_b) - 180.0) < 1e-6:
    warning: "{planet}: 两盘恰好对分，短弧中点不存在——A−90° 与 A+90° 两解等价。
              本脚本取 A−90°（= …），组合盘此点存疑。"
```

- 脚本此时取 **A − 90°**。推导：`signed_delta(b, a) = (b − a + 180) % 360 − 180`，
  当 `b = a + 180` 时结果是 **−180**（不是 +180），故
  `circular_midpoint = norm360(a + (−180)/2) = a − 90`。
  验证：`circular_midpoint(0, 180) = 270`（即 A−90，而非 A+90 = 90）。
- ⚠ 简并情形**各软件约定不一，无单一权威**；`⚠ 待核实`。
  脚本固定取 A−90° 并**显式告警**，让解读者知道这是一个约定而非计算结果。

### 2.4 组合盘 ASC / MC——三种流派（勿静默选一）

| 方法 | 做法 | 采用者 |
|---|---|---|
| **A. 中点 MC（+ 由 MC 反推 ASC）** | Composite MC/IC = 两本命 MC 的近中点；**ASC/DSC 用「Composite MC + 出生纬度」查宫位表反导出**（非直接对 ASC 取中点） | Starzology、astro.com/TMA（经典 midpoint composite） |
| **B. 中点 ASC** | Composite ASC = 两本命 ASC 的近中点（MC 各自取中点） | 另一派；与 A 结果常不同 |
| **C. Davison 实盘的角** | 不做中点，用 §3 Davison 真实盘的四轴 | 见 §3 |

> - **对角显示坑**（Starzology 警告）：软件有时把对角显示反（ASC↔DSC、MC↔IC），因近/远中点选择差 180°；实现后须验证角落在预期半圈。
> - ⚠ A 法反推 ASC「用哪个纬度」（两纬度的中点纬度）也有分歧，`⚠ 待核实`。

### 2.5 脚本立场：**只给行星中点，不擅自推四轴**

`synastry.py` 的 `composite` 输出**只含十大行星的中点**与它们之间的相位，**不算 Composite ASC/MC**。脚本 `note` 字段：「组合盘的 ASC/MC 有多种流派算法（中点 MC 反推 vs 中点 ASC vs Davison 实盘），本脚本只给行星中点，不擅自推四轴。」

---

## 3. Davison 关系盘 Davison Relationship Chart

### 3.1 与组合盘的本质区别

| | 组合盘 Composite | Davison |
|---|---|---|
| 本质 | 中点是**数学虚构**，那一刻天上并无此配置 | 取真实的**时间中点 + 地理中点**，起一张**真实存在过的星图**——那一刻行星真的在那些位置 |
| 时间地点 | 无 | **有**，故可再对它做行运 / 推运 |

### 3.2 时间中点

两出生时刻**换算到 UT（协调世界时）后取算术中点**（时区自然抵消）：

```
mid_JD_UT = (natal_JD_UT_A + natal_JD_UT_B) / 2.0
# 例: 同日 12:00 与 18:05 → 15:02:30
```

### 3.3 地理中点——流派分歧

| 流派 | 做法 |
|---|---|
| **经典 Davison（Ronald C. Davison, 1970s）/ astro.com「uncorrected」** | 纬度、经度各取**算术中点**（简单平均）；经度须先按短弧处理 ±180° 环绕：`mid_lat=(lat_A+lat_B)/2`、`mid_lon=(lon_A+lon_B)/2` |
| **球面 / 大圆中点 (great-circle midpoint)** | 把两地当球面点求大圆最短弧中点（跨国际日期变更线也稳） |

> ⚠ 两法在两地相距近时差别小、相距远（尤其跨经度大）时可差若干度，**无单一权威**，`⚠ 待核实`。建议默认「经纬度算术平均 + 经度短弧处理」以匹配经典 Davison，great-circle 作可选。

### 3.4 起盘

用 `mid_JD_UT` 与 `(mid_lat, mid_lon)` 当一张普通本命盘，正常算行星与四轴。

### 3.5 脚本立场：**尚未实现 Davison**

`synastry.py` **目前不实现 Davison 关系盘**（只做比较盘 + 组合盘）。要 Davison 须另按 §3.2–3.4 起真实盘。如实说明，不假装已支持。

---

## 4. 太阳返照盘 Solar Return（可选层）

### 4.1 定义与计算

每年太阳**精确回到本命太阳黄经的度分秒**那一刻起一张盘，管到下一次返照（约一年）：

```
求 JD_sr 使  太阳黄经(JD_sr) == 本命太阳黄经   (度分秒级)
```

- 该时刻可能落在生日**前后约 ±24 小时**内，非恰在生日当天。
- **地点约定（流派）**：用出生地 vs 用当年实际所在地（relocated solar return）——四轴/宫位随地点变，须显式选择。

### 4.2 岁差修正——流派分歧

| 流派 | 做法 |
|---|---|
| **不修正（最常见）** | 回到相同**回归黄道**度数 |
| **修正岁差 (precessed / sidereal-corrected)** | 让太阳真正回到相对恒星的同一位置 |

> 两法差约「岁差 × 年龄」，几十岁可差近 1°。Bradley、Eshelman、Robert Hand 建议对返照盘做岁差修正。须显式选一。

---

## 5. 脚本调用与输出速览

```bash
python3 synastry.py --a alice.json --b bob.json
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `--a` / `--b` | 必填 | 两人的 `natal_chart.py --json` 输出 |
| `--orbs` | **`tight`** | `modern` / `traditional` / `tight` |
| `--no-minor` | 关 | 关掉小相位 |
| `--no-composite` | 关 | 只出比较盘，不出组合盘 |

输出关键字段：`cross_aspects`（跨盘相位）、`a_planets_in_b_houses` / `b_planets_in_a_houses`（不对称落宫）、`composite.planets`（行星中点，无四轴）、`composite.aspects`、`warnings`（含对分简并告警、缺宫位告警）。

---

## 参考来源

- Starzology — Midpoint Composite Charts（近/远中点、5°天秤+5°狮子→5°处女、ASC 由 MC 反推、对角显示坑）: https://www.starzology.com/midpoint-composite-charts/
- Starzology — Davison Relationship Charts（时间中点、地理中点）: https://www.starzology.com/davison/
- astro.com / The Mountain Astrologer — The Davison Relationship Chart: https://www.astro.com/astrology/tma_article150106_e.htm
- PlutonicDesire — Davison Chart: https://plutonicdesire.net/davison-chart/
- WildWitchWest — Synastry, Composite, Davison, Coalescent（技法分工）: https://www.wildwitchwest.com/single-post/relationship-astrology-techniques-synastry-composite-davison-and-coalescent-charts
- Celesian — Synastry Aspects Explained（Sun-Moon / Venus-Mars / Saturn、合盘 orbs 6–8°）: https://www.celesian.com/blog/synastry-aspects-meaning-relationship-astrology
- Patchwork Soul — Aspects & Orbs（合盘 orb 收紧）: https://www.patchworksoul.life/astrology-blog/aspects-orbs
- Astro-Seek — Solar Return Chart（回到本命太阳精确度分秒、±24h、relocated）: https://horoscopes.astro-seek.com/solar-return-chart
- Dark Star Astrology — Solar Return Charts（precessed vs tropical 返照）: https://darkstarastrology.com/solar-return-charts-interpretation/
