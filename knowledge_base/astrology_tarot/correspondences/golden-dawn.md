# 黄金黎明 塔罗 ↔ 占星 对应桥 · LLM 速查表

> 用途：把一张抽出的牌翻译成黄道上的一个位置（星座/度数/旬星/行星/希伯来字母/生命之树路径），使牌与本命盘可以「同宫对读」。脚本 `scripts/_correspondences.py` 按黄金黎明《Book T》的规则**推导**36 旬与 12 宫廷跨座区间（迦勒底序 + 各花色三分性），本文件是它的人读镜像，`test_scripts.py` 逐行核对二者一致。
>
> - **权威基线**：黄金黎明《Book T》（Mathers/Westcott，1888）为一手源；Waite 的 RWS 与 Crowley 的 Thoth 均由此派生。
> - **牌名以脚本 `_tarot_common.py` 的 `name_zh` 为准**（愚者/隐者/倒吊人/皇后/侍从/骑士/国王…），与研究稿的异名（愚人/隐士/吊人/王后…）不同处一律采脚本名。
> - **三大分歧如实并列，绝不静默择一**：① Tzaddi 争议（皇帝↔星星 字母/路径）② 力量↔正义（8↔11 编号）③ 宫廷牌 RWS 国王/骑士 ↔ Thoth Knight/Prince 两派对位。
> - **定位**：占星-塔罗对应是文化参照与自我反思的符号系统，**非命运预测**；本文不作确定性未来断言。`⚠ 待核实` = 未从一手源逐字核对。

---

## 1. 22 张大阿卡纳 ↔ 占星 / 希伯来字母 / 生命之树路径（完整 22 行）

黄金黎明把《创造之书 Sefer Yetzirah》的希伯来字母三分法套到大阿卡纳：**3 母字母 → 3 元素**（Aleph 风、Mem 水、Shin 火/灵）对应 3 张**元素牌**；**7 复字母 → 7 古典行星**对应 7 张**行星牌**；**12 单字母 → 12 星座**对应 12 张**星座牌**。生命之树 22 条路径编号 **11–32**（Sephirot 占 1–10）。

| id | # | 牌名 | 类别(元素牌/行星牌/星座牌) | 占星对应 | 希伯来字母 | 字母类型 | 路径 | 连接 Sephiroth |
|---|---|---|---|---|---|---|---|---|
| major-00 | 0 | 愚者 The Fool | 元素牌 | 风 Air | א Aleph | 母 Mother | 11 | Kether–Chokmah |
| major-01 | I | 魔术师 The Magician | 行星牌 | 水星 Mercury | ב Beth | 复 Double | 12 | Kether–Binah |
| major-02 | II | 女祭司 The High Priestess | 行星牌 | 月亮 Moon | ג Gimel | 复 Double | 13 | Kether–Tiphereth |
| major-03 | III | 皇后 The Empress | 行星牌 | 金星 Venus | ד Daleth | 复 Double | 14 | Chokmah–Binah |
| major-04 | IV | 皇帝 The Emperor | 星座牌 | 白羊 Aries ⚠见§1.1 | ה Heh | 单 Simple | 15 | Chokmah–Tiphereth |
| major-05 | V | 教皇 The Hierophant | 星座牌 | 金牛 Taurus | ו Vav | 单 Simple | 16 | Chokmah–Chesed |
| major-06 | VI | 恋人 The Lovers | 星座牌 | 双子 Gemini | ז Zayin | 单 Simple | 17 | Binah–Tiphereth |
| major-07 | VII | 战车 The Chariot | 星座牌 | 巨蟹 Cancer | ח Cheth | 单 Simple | 18 | Binah–Geburah |
| major-08 | VIII | 力量 Strength | 星座牌 | 狮子 Leo ⚠见§1.2 | ט Teth | 单 Simple | 19 | Chesed–Geburah |
| major-09 | IX | 隐者 The Hermit | 星座牌 | 处女 Virgo | י Yod | 单 Simple | 20 | Chesed–Tiphereth |
| major-10 | X | 命运之轮 Wheel of Fortune | 行星牌 | 木星 Jupiter | כ Kaph | 复 Double | 21 | Chesed–Netzach |
| major-11 | XI | 正义 Justice | 星座牌 | 天秤 Libra ⚠见§1.2 | ל Lamed | 单 Simple | 22 | Geburah–Tiphereth |
| major-12 | XII | 倒吊人 The Hanged Man | 元素牌 | 水 Water | מ Mem | 母 Mother | 23 | Geburah–Hod |
| major-13 | XIII | 死神 Death | 星座牌 | 天蝎 Scorpio | נ Nun | 单 Simple | 24 | Tiphereth–Netzach |
| major-14 | XIV | 节制 Temperance | 星座牌 | 射手 Sagittarius | ס Samekh | 单 Simple | 25 | Tiphereth–Yesod |
| major-15 | XV | 恶魔 The Devil | 星座牌 | 摩羯 Capricorn | ע Ayin | 单 Simple | 26 | Tiphereth–Hod |
| major-16 | XVI | 高塔 The Tower | 行星牌 | 火星 Mars | פ Peh | 复 Double | 27 | Netzach–Hod |
| major-17 | XVII | 星星 The Star | 星座牌 | 水瓶 Aquarius ⚠见§1.1 | צ Tzaddi | 单 Simple | 28 | Netzach–Yesod |
| major-18 | XVIII | 月亮 The Moon | 星座牌 | 双鱼 Pisces | ק Qoph | 单 Simple | 29 | Netzach–Malkuth |
| major-19 | XIX | 太阳 The Sun | 行星牌 | 太阳 Sun | ר Resh | 复 Double | 30 | Hod–Yesod |
| major-20 | XX | 审判 Judgement | 元素牌 | 火 Fire（+灵 Spirit） | ש Shin | 母 Mother | 31 | Hod–Malkuth |
| major-21 | XXI | 世界 The World | 行星牌 | 土星 Saturn | ת Tau | 复 Double | 32 | Yesod–Malkuth |

**三类牌小结**：
- **3 元素牌**：愚者=风、倒吊人=水、审判=火/灵（母字母 Shin=火，黄金黎明把「灵/以太」并入，故常写「火/灵」）。
- **7 行星牌**：魔术师=水星、女祭司=月亮、皇后=金星、命运之轮=木星、**高塔=火星**、太阳=太阳、世界=土星。（注意：火星是**高塔**，力量 Strength 是狮子座的**星座牌**，不是行星牌。）
- **12 星座牌**：皇帝=白羊、教皇=金牛、恋人=双子、战车=巨蟹、力量=狮子、隐者=处女、正义=天秤、死神=天蝎、节制=射手、恶魔=摩羯、星星=水瓶、月亮=双鱼（按黄道顺序恰好 12 张）。

### 1.1 Tzaddi 争议 —— 皇帝/星星 字母·路径交换（Crowley vs 黄金黎明/Waite）

1904 年《律法之书》口述「Tzaddi is not the Star」。Crowley 据此把**皇帝**与**星星**在生命之树上的**希伯来字母与路径对调**，但**保留两张牌各自的星座**。

| | 皇帝 The Emperor | 星星 The Star |
|---|---|---|
| **黄金黎明原版 / Waite(RWS)** | ה Heh · 路径 15 · **白羊 Aries** | צ Tzaddi · 路径 28 · **水瓶 Aquarius** |
| **Crowley / Thoth（交换后）** | **צ Tzaddi · 路径 28** · 白羊 Aries | **ה Heh · 路径 15** · 水瓶 Aquarius |

- **不变**：皇帝恒=白羊，星星恒=水瓶（塔罗↔星座对应在三系中稳定，查表可放心用）。
- **变化**：仅「希伯来字母 / 树路径」在 Thoth 中对调。
- **脚本行为**：`_correspondences.py` 对 `major-04`/`major-17` 保留黄金黎明字母，另附 `thoth_override` 记录 Crowley 的换配；星座字段不分叉。若只查「牌→星座」三系一致；若查「牌→字母/路径」须区分 GD·RWS 与 Thoth。

### 1.2 力量 ↔ 正义（编号 8 ↔ 11）三系对照

**字母/星座恒定**：力量系=Teth(ט)=**狮子**=路径19；正义系=Lamed(ל)=**天秤**=路径22。三系只有「牌面编号」和「牌名」在变。

| 体系 | 编号 VIII (8) | 编号 XI (11) | 说明 |
|---|---|---|---|
| **马赛 Tarot de Marseille** | **正义**（天秤） | **力量/刚毅**（狮子） | 最早的编号传统 |
| **黄金黎明 / RWS-Waite** | **力量**（狮子/Teth） | **正义**（天秤/Lamed） | 为使牌序与黄道顺序（狮子在天秤前）一致而对调 |
| **Crowley / Thoth** | **调整 Adjustment**（正义，天秤/Lamed） | **欲望 Lust**（力量，狮子/Teth） | 编号退回马赛式，却保留 GD 的星座与字母 |

- **查表锚点以「星座」为准最稳妥**：狮子→力量类牌、天秤→正义类牌，三系恒定。脚本对 `major-08`/`major-11` 各挂 `number_dispute` 标记，提示辈分/编号的分歧而不改星座。

---

## 2. 36 张点数牌（2–10 × 4 花色）↔ 36 旬星（Decans）完整 36 行

**规则**：从「权杖二 = 白羊第一旬」起，把 36 张点数牌顺序钉在黄道 36 旬上，止于「星币十 = 处女末旬」。花色→元素→星座三分：权杖=火（白羊/狮子/射手）、圣杯=水（巨蟹/天蝎/双鱼）、宝剑=风（天秤/水瓶/双子）、星币=土（摩羯/金牛/处女）；每花色内 **2·3·4=本位、5·6·7=固定、8·9·10=变动**。旬星主管按**迦勒底序 火星→太阳→金星→水星→月亮→土星→木星**逐旬顺推。牌名两套：Book T「Lord of…」全称 / Thoth 单词名，含义一致。**度数为权威锚点**。

| 牌 | 星座区间(10°) | 旬星主管 | Book T 牌名 | Thoth 牌名 |
|---|---|---|---|---|
| 权杖二 2 of Wands | 白羊 0°–10° | 火星 Mars | Lord of Dominion | Dominion 支配 |
| 权杖三 3 of Wands | 白羊 10°–20° | 太阳 Sun | Lord of Established Strength | Virtue 美德 |
| 权杖四 4 of Wands | 白羊 20°–30° | 金星 Venus | Lord of Perfected Work | Completion 完成 |
| 权杖五 5 of Wands | 狮子 0°–10° | 土星 Saturn | Lord of Strife | Strife 争斗 |
| 权杖六 6 of Wands | 狮子 10°–20° | 木星 Jupiter | Lord of Victory | Victory 胜利 |
| 权杖七 7 of Wands | 狮子 20°–30° | 火星 Mars | Lord of Valour | Valour 英勇 |
| 权杖八 8 of Wands | 射手 0°–10° | 水星 Mercury | Lord of Swiftness | Swiftness 迅捷 |
| 权杖九 9 of Wands | 射手 10°–20° | 月亮 Moon | Lord of Great Strength | Strength 力量 |
| 权杖十 10 of Wands | 射手 20°–30° | 土星 Saturn | Lord of Oppression | Oppression 压迫 |
| 圣杯二 2 of Cups | 巨蟹 0°–10° | 金星 Venus | Lord of Love | Love 爱 |
| 圣杯三 3 of Cups | 巨蟹 10°–20° | 水星 Mercury | Lord of Abundance | Abundance 丰盛 |
| 圣杯四 4 of Cups | 巨蟹 20°–30° | 月亮 Moon | Lord of Blended Pleasure | Luxury 逸乐 |
| 圣杯五 5 of Cups | 天蝎 0°–10° | 火星 Mars | Lord of Loss in Pleasure | Disappointment 失望 |
| 圣杯六 6 of Cups | 天蝎 10°–20° | 太阳 Sun | Lord of Pleasure | Pleasure 欢愉 |
| 圣杯七 7 of Cups | 天蝎 20°–30° | 金星 Venus | Lord of Illusionary Success | Debauch 沉溺 |
| 圣杯八 8 of Cups | 双鱼 0°–10° | 土星 Saturn | Lord of Abandoned Success | Indolence 怠惰 |
| 圣杯九 9 of Cups | 双鱼 10°–20° | 木星 Jupiter | Lord of Material Happiness | Happiness 幸福 |
| 圣杯十 10 of Cups | 双鱼 20°–30° | 火星 Mars | Lord of Perfected Success | Satiety 满足 |
| 宝剑二 2 of Swords | 天秤 0°–10° | 月亮 Moon | Lord of Peace Restored | Peace 和平 |
| 宝剑三 3 of Swords | 天秤 10°–20° | 土星 Saturn | Lord of Sorrow | Sorrow 悲伤 |
| 宝剑四 4 of Swords | 天秤 20°–30° | 木星 Jupiter | Lord of Rest from Strife | Truce 休战 |
| 宝剑五 5 of Swords | 水瓶 0°–10° | 金星 Venus | Lord of Defeat | Defeat 挫败 |
| 宝剑六 6 of Swords | 水瓶 10°–20° | 水星 Mercury | Lord of Earned Success | Science 理智 |
| 宝剑七 7 of Swords | 水瓶 20°–30° | 月亮 Moon | Lord of Unstable Effort | Futility 徒劳 |
| 宝剑八 8 of Swords | 双子 0°–10° | 木星 Jupiter | Lord of Shortened Force | Interference 干扰 |
| 宝剑九 9 of Swords | 双子 10°–20° | 火星 Mars | Lord of Despair and Cruelty | Cruelty 残酷 |
| 宝剑十 10 of Swords | 双子 20°–30° | 太阳 Sun | Lord of Ruin | Ruin 毁灭 |
| 星币二 2 of Disks | 摩羯 0°–10° | 木星 Jupiter | Lord of Harmonious Change | Change 变化 |
| 星币三 3 of Disks | 摩羯 10°–20° | 火星 Mars | Lord of Material Works | Works 工作 |
| 星币四 4 of Disks | 摩羯 20°–30° | 太阳 Sun | Lord of Earthly Power | Power 权力 |
| 星币五 5 of Disks | 金牛 0°–10° | 水星 Mercury | Lord of Material Trouble | Worry 忧虑 |
| 星币六 6 of Disks | 金牛 10°–20° | 月亮 Moon | Lord of Material Success | Success 成功 |
| 星币七 7 of Disks | 金牛 20°–30° | 土星 Saturn | Lord of Success Unfulfilled | Failure 失败 |
| 星币八 8 of Disks | 处女 0°–10° | 太阳 Sun | Lord of Prudence | Prudence 审慎 |
| 星币九 9 of Disks | 处女 10°–20° | 金星 Venus | Lord of Material Gain | Gain 收获 |
| 星币十 10 of Disks | 处女 20°–30° | 水星 Mercury | Lord of Wealth | Wealth 财富 |

**迦勒底序自检**（火→日→金→水→月→土→木 循环，共 36，无重复无遗漏）：
白羊[火·日·金] 金牛[水·月·土] 双子[木·火·日] 巨蟹[金·水·月] 狮子[土·木·火] 处女[日·金·水] 天秤[月·土·木] 天蝎[火·日·金] 射手[水·月·土] 摩羯[木·火·日] 水瓶[金·水·月] 双鱼[土·木·火]。✅ 与上表逐格吻合，与脚本 `all_decans()` 推导一致。
> 星币花色的英文在本表用 Thoth 的 **Disks**（脚本把 Disks 与 Pentacles 同映射为 `pentacles`）。近似日期逐年 ±1~2 天浮动，故本表只列度数锚点，不列日期。⚠ 精确入座时刻需按年历计算。

---

## 3. 4 张 Ace ↔ 元素之根 / 四界 / 象限 / 季节

**4 Ace = 各元素「力量之根 Root of the Powers of …」**，是生命之树最高 Sephirah **Kether** 在四界的投影，**不落具体旬/度数**，统辖整个元素。《Book T》：四 Ace 置于宇宙北极统辖其旋转；同花色**公主**则为其「宝座」，统辖以本元素固定（基路伯）星座为中心的天区象限。

| Ace（脚本名） | 全称(Book T) | 元素 | 四界 | 统辖象限（固定星座居中） | 季节 |
|---|---|---|---|---|---|
| 权杖王牌 Ace of Wands | Root of the Powers of Fire | 火 Fire | Atziluth 神性界 | 巨蟹·狮子·处女（固定火象**狮子**居中） | 夏 |
| 圣杯王牌 Ace of Cups | Root of the Powers of Water | 水 Water | Briah 创造界 | 天秤·天蝎·射手（固定水象**天蝎**居中） | 秋 |
| 宝剑王牌 Ace of Swords | Root of the Powers of Air | 风 Air | Yetzirah 形塑界 | 摩羯·水瓶·双鱼（固定风象**水瓶**居中） | 冬 |
| 星币王牌 Ace of Pentacles | Root of the Powers of Earth | 土 Earth | Assiah 物质界 | 白羊·金牛·双子（固定土象**金牛**居中） | 春 |

- 基路伯（Cherubic）星座 = 四固定星座 金牛/狮子/天蝎/水瓶（对应牛/狮/鹰-蝎/人）。**Ace 与同花色公主（侍从）共同统辖同一象限**（Ace=根/北极点，公主=其宝座/天区）。

---

## 4. 16 张宫廷牌 ↔ 元素组合 + 黄道区间

### 4.1 黄金黎明 / Thoth「原生」四阶（无歧义锚点，优先使用）

黄金黎明/Thoth 四阶 **Knight(骑士)、Queen(王后)、Prince(王子)、Princess(公主)** 对应神名 **YHVH**：Knight=Yod(父/火)、Queen=首 Heh(母/水)、Prince=Vav(子/风)、Princess=末 Heh(女/土)。花色本身有元素，宫廷阶再叠一层（如「火中之水」）。**Knight/Queen/Prince 各统辖跨两星座的 30° 弧（前座20°→次座20°）；Princess 不辖旬，统辖一个象限**。

| 阶(Thoth) | YHVH/元素层 | 权杖 Wands(火) | 圣杯 Cups(水) | 宝剑 Swords(风) | 星币 Disks(土) |
|---|---|---|---|---|---|
| **Knight 骑士** | Yod·火 | 火中之火 天蝎20°–射手20° | 火中之水 水瓶20°–双鱼20° | 火中之风 金牛20°–双子20° | 火中之土 狮子20°–处女20° |
| **Queen 王后** | Heh·水 | 水中之火 双鱼20°–白羊20° | 水中之水 双子20°–巨蟹20° | 水中之风 处女20°–天秤20° | 水中之土 射手20°–摩羯20° |
| **Prince 王子** | Vav·风 | 风中之火 巨蟹20°–狮子20° | 风中之水 天秤20°–天蝎20° | 风中之风 摩羯20°–水瓶20° | 风中之土 白羊20°–金牛20° |
| **Princess 公主** | 末Heh·土 | 土中之火 象限巨蟹·狮子·处女 | 土中之水 象限天秤·天蝎·射手 | 土中之风 象限摩羯·水瓶·双鱼 | 土中之土 象限白羊·金牛·双子 |

> 例：**权杖王后 = 双鱼20°–白羊20°**（双鱼第三旬 20–30° + 白羊前两旬 0–20°）。12 个跨座 30° 区间与脚本 `_court_span()` 推导逐张一致；公主象限 = 同花色 Ace 象限。

### 4.2 ⚠ 换位争议：Thoth/GD ↔ RWS 宫廷牌两派对位（互不相容）

Waite 在 RWS 用回马赛式 **King(国王)、Queen(皇后)、Knight(骑士)、Page(侍从)**，且**从未公布宫廷牌的占星归属**——RWS 的任何宫廷占星都是「回填自黄金黎明」。回填时如何把 RWS 四阶对上 Thoth 四阶，有两派：

| RWS 阶 | **学派 A：辈分/元素（DuQuette、Greer，最常见）** | **学派 B：姿态/图像（Sternbach、Hermit's Mirror）** |
|---|---|---|
| 国王 King | ≡ Thoth **Knight**（同为最年长男性 / Yod·火） | ≡ Thoth **Prince**（同为坐姿——RWS 国王坐王座、Thoth 王子坐战车） |
| 皇后 Queen | ≡ Thoth **Queen**（一致） | ≡ Thoth **Queen**（一致） |
| 骑士 Knight | ≡ Thoth **Prince**（同为年轻骑马者 / Vav·风） | ≡ Thoth **Knight**（同为骑马者，据 Book T 白马/麦田图像证据） |
| 侍从 Page | ≡ Thoth **Princess**（一致） | ≡ Thoth **Princess**（一致） |

**无争议的 8 张**（Queen/Page，脚本单一返回）：

| RWS 牌 | GD 原生阶 | 元素中之元素 | 黄道区间 / 象限 |
|---|---|---|---|
| 权杖皇后 | Queen 王后 | 水中之火 | 双鱼20°–白羊20° |
| 权杖侍从 | Princess 公主 | 土中之火 | 象限 巨蟹·狮子·处女（不辖旬度） |
| 圣杯皇后 | Queen 王后 | 水中之水 | 双子20°–巨蟹20° |
| 圣杯侍从 | Princess 公主 | 土中之水 | 象限 天秤·天蝎·射手 |
| 宝剑皇后 | Queen 王后 | 水中之风 | 处女20°–天秤20° |
| 宝剑侍从 | Princess 公主 | 土中之风 | 象限 摩羯·水瓶·双鱼 |
| 星币皇后 | Queen 王后 | 水中之土 | 射手20°–摩羯20° |
| 星币侍从 | Princess 公主 | 土中之土 | 象限 白羊·金牛·双子 |

**有争议的 8 张**（King/Knight，脚本对每张**同时返回两派**，`disputed: true`，不静默择一）：

| RWS 牌 | 学派 A 对应·元素 | 学派 A 区间 | 学派 B 对应·元素 | 学派 B 区间 |
|---|---|---|---|---|
| 权杖国王 | Thoth Knight·火中之火 | 天蝎20°–射手20° | Thoth Prince·风中之火 | 巨蟹20°–狮子20° |
| 权杖骑士 | Thoth Prince·风中之火 | 巨蟹20°–狮子20° | Thoth Knight·火中之火 | 天蝎20°–射手20° |
| 圣杯国王 | Thoth Knight·火中之水 | 水瓶20°–双鱼20° | Thoth Prince·风中之水 | 天秤20°–天蝎20° |
| 圣杯骑士 | Thoth Prince·风中之水 | 天秤20°–天蝎20° | Thoth Knight·火中之水 | 水瓶20°–双鱼20° |
| 宝剑国王 | Thoth Knight·火中之风 | 金牛20°–双子20° | Thoth Prince·风中之风 | 摩羯20°–水瓶20° |
| 宝剑骑士 | Thoth Prince·风中之风 | 摩羯20°–水瓶20° | Thoth Knight·火中之风 | 金牛20°–双子20° |
| 星币国王 | Thoth Knight·火中之土 | 狮子20°–处女20° | Thoth Prince·风中之土 | 白羊20°–金牛20° |
| 星币骑士 | Thoth Prince·风中之土 | 白羊20°–金牛20° | Thoth Knight·火中之土 | 狮子20°–处女20° |

**脚本约定**：`_court()` 对 `king`/`knight` 返回 `{"disputed": true, "schools": {"A": …, "B": …}}`，两派 span **必不相等**（`test_king_and_knight_return_both_schools_without_choosing` 断言）；`queen`/`page` 返回单一值。学派 A 现代教学更常见（按 YHVH 家庭辈分），学派 B 依据 Pamela Colman Smith 承自 Book T 的骑马/端坐图像细节；**Waite 本人未表态**，故务必以 §4.1 的 GD 原生阶为锚点。⚠ Book T 手稿在「King vs Knight」措辞上亦有未统一残留，Crowley 将最年长男性阶正式定名为「Knight」。

---

## 5. 元素尊贵（Elemental Dignities）

黄金黎明用元素相生相克，判断**相邻牌**如何强化/削弱中心牌。**主动 = 火 + 风；被动 = 水 + 土。**

| 关系 | 组合 | 效果（脚本 `elemental_dignity()` 返回） |
|---|---|---|
| 同元素 | 火+火 / 水+水 等 | **同元素·极大强化（吉凶俱放大）** |
| 友好（主动对） | 火 ↔ 风 | **友好·互相强化**（同为主动，风给火智性推力） |
| 友好（被动对） | 水 ↔ 土 | **友好·互相强化**（同为被动，土给水稳固根基） |
| 敌对 | 火 ↔ 水 | **敌对·互相削弱**（水火不容） |
| 敌对 | 风 ↔ 土 | **敌对·互相削弱**（厚土拖垮轻风） |
| 中性偏弱 | 火↔土 / 风↔水 | **中性偏弱·微友好**（共享一属性；较同元素或主动/被动对弱） |

- 精简版（最常引用）：「**火水相克、风土相克，二者互弱；其余组合皆友好；同花色/同元素最强。**」
- ⚠ 流派分歧：经典黄金黎明把「火土/风水」视作中性或弱；Anthony Louis 主张除「火⇔水、风⇔土」两对纯敌对外其余皆友好。脚本默认前者（中性偏弱），两说并存。
- **三牌组读法**：中心牌最重要，由左右侧翼调制——同元素/友好侧翼→强化；敌对侧翼→削弱；一强一弱可相互抵消而「失格 ill-dignified」。**方向性**：「火牌影响水牌」与「水牌影响火牌」效果不对称，须分别判断。用途：判断本次解读里「哪张牌说话最大声」，以及宫廷牌的强弱。

---

## 6. Crowley/Thoth 与黄金黎明差异一览

| 维度 | 黄金黎明 / RWS(Waite) | Crowley / Thoth | 备注 |
|---|---|---|---|
| 皇帝/星星 字母·路径 | 皇帝=Heh/15；星星=Tzaddi/28 | **对调**：皇帝=Tzaddi/28；星星=Heh/15 | 星座不变，§1.1 |
| 力量/正义 编号 | 力量=VIII、正义=XI | Adjustment=VIII(天秤)、Lust=XI(狮子) | 星座/字母不变，§1.2 |
| 大牌改名 | 传统名 | Magus/Adjustment/Fortune/**Lust**/**Art**/**Aeon**/**The Universe** 等 | 占星归属基本沿用 GD |
| 宫廷阶命名 | King/Queen/Knight/Page（马赛式） | Knight/Queen/Prince/Princess | 对位两派争议，§4.2 |
| 点数牌牌名 | Book T「Lord of…」 | 单词名（Dominion、Debauch…） | 含义一致，§2 |
| 外行星 | 仅七古典行星 + 四元素 | 文本额外把天王/海王/冥王与元素牌**联想** | ⚠ 外行星非 GD 原始体系，属后加现代联想 |
| 旬星/宫廷区间 | 同（源自 Book T） | 同（沿用 Book T） | 三系通用 |

**一句话**：Thoth 在占星-旬星-宫廷区间层面几乎完全继承黄金黎明；真正分歧集中在 (a) 皇帝/星星字母-路径对调、(b) 力量/正义编号、(c) 大牌与宫廷牌命名——「缝合塔罗与占星」时必须显式区分。

---

## 参考来源

**大阿卡纳 / 生命之树路径 / 希伯来字母**
- Journey with Mishka — Major Arcana Golden Dawn：https://www.journeywithmishka.co.uk/understanding-tarot-major-arcana-in-golden-dawn-system
- Global Spiritual Studies — 22 Paths of the Kabbalah Tree：https://globalspiritualstudies.com/kabbalah-paths-tarot-correspondences/
- Labyrinthos — Tarot and the Tree of Life Correspondences：https://labyrinthos.co/blogs/learn-tarot-with-labyrinthos-academy/the-tarot-and-the-tree-of-life-correspondences

**Tzaddi / 皇帝-星星交换**
- College & Temple of Thelema — "Tzaddi is not the Star"：https://thelema.org/forum/topic/13531/tzaddi-is-not-the-star
- Mystic Banana / Tarot History Forum（HTTP 403，经搜索摘要引用）

**力量 / 正义（8↔11）**
- C. LaVielle — The Strength-Justice Tarot Controversy：https://www.clavielle.com/the-strength-justice-tarot-controversy/
- Boisterous Beholding — Why Waite switched Justice and Strength：https://wmjas.wordpress.com/2014/07/21/why-waite-switched-justice-and-strength/

**36 旬星 / 点数牌**
- Mary K. Greer — The Golden Dawn Minor Arcana（36 旬完整表核对）：https://marykgreer.com/2008/03/04/the-golden-dawn-minor-arcana/
- Lunarcana — The 36 Decans：https://lunarcana.app/en/guide/decans
- Parsifal the Scribe — The Tarot and the Chaldean Decanates：https://dubyah48.medium.com/the-tarot-and-the-chaldean-decanates-5677795da99c

**宫廷牌 / Ace / 象限**
- Hermit's Mirror — Exploring the Minor Arcana through Astrology, Part 3：https://www.hermitsmirror.com/musings/exploring-the-minor-arcana-through-astrology-part-3
- Michael Sternbach — How the Court Cards of various decks really relate：https://michaelsternbach.wordpress.com/2015/08/23/how-do-the-courts-cards-of-various-decks-really-relate-to-one-another/
- Tabula Mundi — The Tarot Princesses: Between Heaven and Earth：https://www.tabulamundi.com/the-tarot-princesses-between-heaven-and-earth/
- Golden Dawn《Book T》(Mathers/Felkin, 1888) 扫描件（图片 PDF，未 OCR，转引检索摘要）：https://benebellwen.com/wp-content/uploads/2013/02/mathers-and-felkin-golden-dawn-book-t-the-tarot-1888.pdf

**元素尊贵**
- Corax — Elemental Dignities in Tarot (Golden Dawn)：https://www.corax.com/tarot/elemental-dignities.html
- Mary K. Greer — Elemental Dignities：https://marykgreer.com/2008/02/05/24/
- Anthony Louis — Elemental Dignities in Tarot Readings：https://tonylouis.wordpress.com/2022/01/08/elemental-dignities-in-tarot-readings/

> ⚠ 待核实：① 旬星精确日期需按年历计算（本表仅列度数锚点）；② Book T 一手原文为图片扫描件，Ace/北极象限表述转引二手权威（Tabula Mundi、Hermit's Mirror）与检索摘要；③ RWS 宫廷牌占星区间为体系性无定论（§4.2），Waite 未给官方值，两派并列。
