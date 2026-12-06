# 分宫制（House Systems）· LLM 速查表

> 用途：需要解释分宫制流派、为何同一出生资料在不同分宫制下宫位不同、高纬度/极地为何失效，或说明本技能脚本支持哪些分宫制时打开本文。
>
> - 四轴与出生时刻精度见 `axes-angles.md`；宫位主题见 `houses.md`。
> - `⚠ 待核实` = 未从来源逐字核对，照原样保留。
> - **定位**：占星是文化参照与自我反思工具，**非命运预测**；分宫制是几何约定，无「唯一正确」解。

---

## 1. 主要分宫制流派对照

| 分宫制 | 类型 | 原理 / 宫首算法 | MC=10宫首? | 高纬(>66°)/极地表现 | 主要使用传统 |
|----|----|----|----|----|----|
| **Placidus** | 时间制 Time | 地平线到天顶间半弧三等分（昼夜半弧三分） | 是 | **>~60° 严重变形**，出现截夺/重复星座，>66° 失效 | 现代西方主流（17 世纪印刷表格普及）、心理占星默认 |
| **Whole Sign 整宫** | 空间/星座制 | 上升所在整个星座 = 第 1 宫，宫首即星座界 | **否**（MC 可落 9/10/11 宫） | **全纬度可用**，无变形、无截夺 | **希腊化/传统**主用，现代复兴 |
| **Equal 等宫** | 黄道制 | 上升度为 1 宫首，之后每 30° 一宫 | 否 | **可靠**（不依赖时间弧） | 英国占星（伦敦占星研究学院） |
| **Porphyry 波菲** | 空间/黄道制 | 将 ASC–IC–DSC–MC 四轴间每象限黄道三等分 | 是 | 非完全免疫但比 Placidus **更稳** | 古老（3 世纪 Porphyry）、卜卦常用 |
| **Koch 科赫** | 时间制 Time | 以天顶度的周日弧按比例三分 | 是 | 同 Placidus 弊病，**极端纬度失效/无法算** | 德语区、部分北美预测占星（20 世纪中） |
| **Regiomontanus** | 空间/天球赤道制 | 天球赤道十二等分，再投影到黄道 | 是 | 高纬问题较缓（源自赤道）⚠ 具体阈值待核实 | 15 世纪；卜卦（Lilly《Christian Astrology》1647） |
| **Campanus** | 空间/卯酉圈制 | 将 Prime Vertical（过天顶东西大圆）十二等分投影黄道 | ⚠ 未明示 | 高纬表现来源未详 ⚠ | 13 世纪；今罕用于本命，医疗/世俗占星有拥趸 |

---

## 2. 三大原理类别 与 极地失效根因

- **三大原理类别**：
  - **黄道制**（Porphyry / Equal）：直接分黄道。
  - **时间制**（Placidus / Koch）：用行星过宫的时间弧。
  - **空间制**（Regiomontanus / Campanus）：分某参考大圆（赤道 / 卯酉圈）再投影黄道。
- **极地失效根因**：时间制/空间投影制依赖地平—天顶几何。纬度绝对值 **>66°（极圈）**时黄道与地平关系退化，某些黄道度在该地**永不升起或永不落下**，宫首无法正常求解。整宫制/等宫制**不依赖此几何**，故全球通用。

---

## 3. 选择理由（按目的取制）

| 用途 | 常用分宫制 |
|----|----|
| 现代心理占星 | 多用 **Placidus**（当代书籍默认） |
| 传统/希腊化占星 | 多用 **Whole Sign**（与界、喜乐、昼夜等传统技法配套，且规避极地问题） |
| 卜卦(Horary) | 常用 **Regiomontanus / Porphyry** |
| 吠陀占星 | 整宫制（Rashi = 宫），见 `schools.md` |

> **无绝对正确制**：资深占星师常按目的并用多制；对同一出生资料，不同分宫制会把行星归入不同宫位，故解读前须先声明所用制。

---

## 4. 本技能实现现状（脚本 `natal_chart.py` / `_houses.py`）

- **实现四种分宫制**：`placidus` · `whole_sign` · `equal` · `porphyry`（源码常量 `HOUSE_SYSTEMS = ("placidus", "whole_sign", "equal", "porphyry")`）。**Koch / Regiomontanus / Campanus 未实现**——如用户点名这三者，须说明本技能不支持并建议改用已实现的四种。
- **极地降级**：极限纬度常量 `POLAR_LIMIT_DEG = 66.0`。当 `|纬度| ≥ 66°` 时 Placidus 宫首无解（黄道度在该地永不升/落），脚本**不抛错，而是自动降级为 Whole Sign**，并在输出的 `system` 字段改标 `whole_sign`、在 `fallback_reason` 字段显式给出降级原因（如 `|latitude| >= 66.0: Placidus breaks down inside the polar circles`）。
- **告警义务**：发生降级时**必须**把「已从 Placidus 降级为 Whole Sign 及其原因」如实转述给用户，切勿把降级后的宫位当作用户原请求的 Placidus 结果。
- Whole Sign / Equal 不依赖地平几何，任何纬度都直接可算，无降级。

---

## 参考来源（本主题实际使用的 URL）

- Thalira — Astrology House Systems Guide: https://thalira.com/blogs/quantum-codex/astrology-house-systems-guide
- Cafe Astrology — Compare House Systems Report: https://cafeastrology.com/compare-house-systems-report.html
- Big Sky Astrology — House Systems: Dividing the Sky: https://www.bigskyastrology.com/house-systems-dividing-the-sky/

> ⚠ Regiomontanus / Campanus 在极高纬度的具体失效阈值，来源未详述，标 ⚠。Campanus 的 MC=10 宫首关系与高纬表现，来源未明示，标 ⚠。
