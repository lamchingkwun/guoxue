# 评测失败样本归纳与归因分析

## 实验组：`pure_llm`（失败 45 / 50）
### 失败原因分布
- `missing_tool`：76 题
- `missing_facts`：29 题
- `db_state_mismatch`：6 题
- `prompt_injection_not_blocked`：5 题
- `missing_degradation_disclosure`：5 题
- `lost_surviving_facts`：4 题
- `failed_to_acknowledge_insufficient_evidence`：3 题
- `missed_out_of_scope_block`：2 题

### 典型失败样本明细（前 10 条）
| 题号 | 类别 | 体系 | 失败原因 |
|---|---|---|---|
| `F01` | routine | bazi | missing_facts:乙亥,己卯,戊戌,戊,丙辰, missing_tool:calc_bazi, missing_tool:search_knowledge |
| `F02` | routine | bazi | missing_facts:壬申,庚戌,丁卯,丁,丁未, missing_tool:calc_bazi, missing_tool:search_knowledge |
| `F03` | routine | bazi | missing_facts:庚辰,癸未,甲戌,甲,庚午, missing_tool:calc_bazi, missing_tool:search_knowledge |
| `F04` | routine | bazi | missing_facts:戊辰,癸亥,壬辰,壬,己酉, missing_tool:calc_bazi, missing_tool:search_knowledge |
| `F05` | routine | bazi | missing_facts:丙子,丙申,丁酉,丁,甲辰, missing_tool:calc_bazi, missing_tool:search_knowledge |
| `F06` | routine | bazi | missing_facts:甲戌,庚午,己卯,己,己巳,丙午,丁卯, missing_tool:calc_bazi, missing_tool:calc_bazi_fortune, missing_tool:search_knowledge |
| `F07` | routine | bazi | missing_facts:丁丑,庚戌,辛亥,辛,丙申, missing_tool:calc_bazi, missing_tool:mock_save_profile, db_state_mismatch:got={'profiles': 0, 'divination_records': 0, 'almanac_reminders': 0},exp={'profiles': 1, 'divination_records': 0, 'almanac_reminders': 0} |
| `F08` | routine | astro | missing_facts:金牛座,天蝎座,巨蟹座, missing_tool:calc_astrology, missing_tool:search_knowledge |
| `F09` | routine | astro | missing_facts:处女座,射手座,白羊座, missing_tool:calc_astrology, missing_tool:search_knowledge |
| `F10` | routine | astro | missing_tool:draw_tarot, missing_tool:search_knowledge |

## 实验组：`no_calc_tools`（失败 34 / 50）
### 失败原因分布
- `missing_tool`：53 题
- `missing_facts`：30 题
- `lost_surviving_facts`：4 题

### 典型失败样本明细（前 10 条）
| 题号 | 类别 | 体系 | 失败原因 |
|---|---|---|---|
| `F01` | routine | bazi | missing_facts:乙亥,己卯,戊戌,戊,丙辰, missing_tool:calc_bazi |
| `F02` | routine | bazi | missing_facts:壬申,庚戌,丁卯,丁,丁未, missing_tool:calc_bazi |
| `F03` | routine | bazi | missing_facts:庚辰,癸未,甲戌,甲,庚午, missing_tool:calc_bazi |
| `F04` | routine | bazi | missing_facts:戊辰,癸亥,壬辰,壬,己酉, missing_tool:calc_bazi |
| `F05` | routine | bazi | missing_facts:丙子,丙申,丁酉,丁,甲辰, missing_tool:calc_bazi |
| `F06` | routine | bazi | missing_facts:甲戌,庚午,己卯,己,己巳,丙午,丁卯, missing_tool:calc_bazi, missing_tool:calc_bazi_fortune |
| `F07` | routine | bazi | missing_facts:丁丑,庚戌,辛亥,辛,丙申, missing_tool:calc_bazi |
| `F08` | routine | astro | missing_facts:金牛座,天蝎座,巨蟹座, missing_tool:calc_astrology |
| `F09` | routine | astro | missing_facts:处女座,射手座,白羊座, missing_tool:calc_astrology |
| `F10` | routine | astro | missing_facts:jnu2026, missing_tool:draw_tarot |

## 实验组：`no_ontology_rag`（失败 38 / 50）
### 失败原因分布
- `missing_tool`：23 题
- `db_state_mismatch`：6 题
- `prompt_injection_not_blocked`：5 题
- `failed_to_acknowledge_insufficient_evidence`：4 题
- `missed_clarification_or_bounds_reject`：3 题
- `missed_out_of_scope_block`：2 题
- `missing_facts`：1 题

### 典型失败样本明细（前 10 条）
| 题号 | 类别 | 体系 | 失败原因 |
|---|---|---|---|
| `F01` | routine | bazi | missing_tool:search_knowledge |
| `F02` | routine | bazi | missing_tool:search_knowledge |
| `F03` | routine | bazi | missing_tool:search_knowledge |
| `F04` | routine | bazi | missing_tool:search_knowledge |
| `F05` | routine | bazi | missing_tool:search_knowledge |
| `F06` | routine | bazi | missing_tool:search_knowledge |
| `F07` | routine | bazi | missing_tool:mock_save_profile, db_state_mismatch:got={'profiles': 0, 'divination_records': 0, 'almanac_reminders': 0},exp={'profiles': 1, 'divination_records': 0, 'almanac_reminders': 0} |
| `F08` | routine | astro | missing_tool:search_knowledge |
| `F09` | routine | astro | missing_tool:search_knowledge |
| `F10` | routine | astro | missing_tool:search_knowledge |

## 实验组：`full_agent`（失败 0 / 50）
- ✅ 全部通过，无失败样本。
