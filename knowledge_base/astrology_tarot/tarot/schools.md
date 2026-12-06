# 三大塔罗流派对照 Schools: RWS · Thoth · Marseille

> 用途：厘清 Rider-Waite-Smith、Thoth-Crowley、Marseille 三系在图像、牌名、8/11 编号、宫廷阶级上的差异，便于识别牌组、做名称映射、说明所用版本。本库默认 RWS；这是文化参照，不是对未来的断定。

## 1. 三大体系总览

| 维度 | Rider-Waite-Smith（RWS）| Thoth（Crowley/Harris）| Marseille（马赛）|
|---|---|---|---|
| 权威文本 | Waite《The Pictorial Key to the Tarot》(1911) | Crowley《The Book of Thoth》(1944) | 无单一权威；传统图像 + Etteilla/后世注释 |
| 成书年代 | 1909（牌）| 1938–1943 绘、1969 出版 | 17–18 世纪定型 |
| 小牌图像 | **全部 56 张具象场景**（Pamela Colman Smith 首创）| 数字牌抽象 + 占星/几何符号 | **数字牌无具象图（pip）**，仅花色符号排列 |
| 读牌方式 | 看图说话 + 关键词 | 占星–卡巴拉–元素严密对应 | **数字 + 花色 + 牌位/邻牌**推演（无场景可「看」）|
| 力量/正义 8/11 | 力量=8、正义=11 | Adjustment=8、Lust=11（占星属性同 RWS）| 正义=8、力量=11 |
| 宫廷四阶 | King–Queen–Knight–Page | Knight–Queen–Prince–Princess | Roi–Reine–Cavalier–Valet（王–后–骑士–侍从）|
| 元素 | 权=火/剑=风（黄金黎明）| 同 RWS（权=火/剑=风）| 原生无元素，后世附加（存在权=风/剑=火对调派，见 `elements-and-numbers.md`）|

> 本库卡牌结构（`scripts/_tarot_common.py`）采 **RWS**：22 大牌 + 权杖/圣杯/宝剑/星币各 14（Ace–10 + 侍从/骑士/皇后/国王）。检测到 Thoth 牌组时须做名称映射（见 §3）。

## 2. ⚠ 力量(Strength) ↔ 正义(Justice) 的 8/11 编号互换（务必讲清）

这是塔罗史上最著名的编号分歧，**三系三种做法**：

| 体系 | 力量 Strength | 正义 Justice | 说明 |
|---|---|---|---|
| **马赛 Tarot de Marseille**（传统，约 1600–1700s）| **XI（11）** La Force | **VIII（8）** La Justice | 四百年传统原始次序：正义在前(8)、力量在后(11)，无占星对应。|
| **黄金黎明 / Rider-Waite-Smith**（Waite & Pamela Colman Smith, 1909）| **VIII（8）** | **XI（11）** | Waite **对调**二者，使之契合黄道次序：8=狮子(Leo，配力量)、11=天秤(Libra，配正义)。RWS 是史上首副如此编号的牌；今英语世界几乎所有牌沿用此序。|
| **Thoth / Crowley**（Adjustment & Lust）| **XI（11）** Lust（欲/放纵）| **VIII（8）** Adjustment（调整）| Crowley **视觉编号回到马赛式**（正义型=8、力量型=11），但**保留黄金黎明的希伯来字母与占星对应**（Lust 仍系狮子/Teth ט，Adjustment 仍系天秤/Lamed ל）。故 Crowley 与 RWS 占星归属一致、可见编号相反。|

### 恒定的与变动的

> **关键结论：星座与希伯来字母在三系恒定，只有编号与牌名在变。**
> - **力量牌**在三系永远系 **狮子座 Leo · 希伯来字母 Teth（ט）**——无论它叫 Strength/La Force/Lust、编号 8 还是 11。
> - **正义牌**在三系永远系 **天秤座 Libra · 希伯来字母 Lamed（ל）**——无论它叫 Justice/La Justice/Adjustment、编号 8 还是 11。
> - 占星依据：狮子(Leo)在天秤(Libra)之前，Waite 为对齐黄道而把「狮子=力量」提到第 8 位。
>
> 脚本 `scripts/_correspondences.py` 据此把**星座作为稳定锚点**（`_NUMBER_DISPUTE`），并列返回三系编号，从不静默择一：
> `major-08`「编号分歧：马赛=XI 力量、RWS/黄金黎明=VIII 力量、Thoth=XI Lust。狮子座与 Teth 在三系恒定。」
> `major-11`「编号分歧：马赛=VIII 正义、RWS/黄金黎明=XI 正义、Thoth=VIII Adjustment。天秤座与 Lamed 在三系恒定。」

**记忆要点**：**RWS：力量=8、正义=11**；**马赛与 Thoth：正义=8、力量=11**（但 Thoth 的深层占星/字母属性同 RWS）。

> ⚠ **一处例外须知**：「希伯来字母恒定」在 8/11 这对牌上严格成立，但**跨全体大牌并非绝对**——Crowley 在《Book of Thoth》中另将**皇帝 ↔ 星星**的希伯来字母/生命之树路径对调（「Tzaddi 不是星星」），惟其**星座（皇帝=白羊、星星=水瓶）仍不变**。此例记录在 `scripts/_correspondences.py` 的 `_THOTH_LETTER_SWAP` 与 `references/correspondences/golden-dawn.md`。即：占星锚点最稳定；字母大体稳定，仅 Crowley 动过皇帝/星星一对。

## 3. ⚠ Thoth/Crowley 大阿卡纳改名对照表（务必标注）

Crowley 系统性改名，将**被动/道德化/基督教色彩**的旧名换为**主动/动态/普世**之名（反映从「Osiris 时代」到「Horus 时代」的意志哲学）：

| # | 传统名(RWS) | Thoth 名 | 中文 | 变化性质 |
|---|---|---|---|---|
| I | The Magician | The Magus | 魔法师/魔士 | 名号升格（RWS 中文=魔术师）|
| II | The High Priestess | The Priestess | 女祭司 | 简化 |
| VIII | Justice | **Adjustment** | 调整 | 「法律裁决」→「自然均衡/微调」（且编号回 8）|
| X | Wheel of Fortune | Fortune | 命运 | 简化（RWS 中文=命运之轮）|
| XI | Strength | **Lust** | 欲望/生命之欲 | 「道德勇力」→「生命力/激情/陶醉」（且编号回 11）|
| XIV | Temperance | **Art** | 艺术 | 「节制克己」→「炼金创造」（RWS 中文=节制）|
| XX | Judgement | **The Aeon** | 新纪元/永劫 | 「末日审判」→「时代更替/演化跃迁」（RWS 中文=审判）|
| XXI | The World | **The Universe** | 宇宙 | 「有限世界」→「整体/全宇宙」（RWS 中文=世界）|

> 其余大牌 Thoth 沿用近似名：The Fool、The Emperor、The Empress、The Hierophant、The Lovers、The Chariot、The Hermit、The Hanged Man、Death、The Devil、The Tower、The Star、The Moon、The Sun。
>
> **实作提醒**：若技能允许用户选牌组，检测到 Thoth 时须做名称映射——
> Magus↔魔术师(major-01)、Adjustment↔正义(major-11)、Lust↔力量(major-08)、Art↔节制(major-14)、Aeon↔审判(major-20)、Universe↔世界(major-21)——并注意 8/11 编号相反但占星属性相同。

## 4. 宫廷牌阶级命名差异（RWS vs 黄金黎明/Thoth vs 马赛）

| RWS | 黄金黎明 / Thoth | 马赛（法） | 次元素（通行推定）| 对位说明 |
|---|---|---|---|---|
| King 国王 | **Knight**（骑士）| Roi（王）| 火 Fire | RWS 之 King ≈ Thoth 之 Knight（成熟主动之火）|
| Queen 皇后 | Queen（皇后）| Reine（后）| 水 Water | 两系一致：滋养、内化之水 |
| Knight 骑士 | **Prince**（王子）| Cavalier（骑士）| 风 Air | RWS 之 Knight ≈ Thoth 之 Prince（行动、心智之风）|
| Page 侍从 | **Princess**（公主）| Valet（侍从）| 土 Earth | RWS 之 Page ≈ Thoth 之 Princess（承载、务实之土）|

> **最易混淆处**：黄金黎明/Thoth 的 **Knight** 对应 RWS 的 **King**（不是 RWS 的 Knight！），Thoth 的 **Prince** 才对应 RWS 的 Knight。命名顺序（King–Queen–Knight–Page vs Knight–Queen–Prince–Princess）不同，切勿按字面同名互换。
>
> ⚠ Waite 本人未在牌中明列宫廷次元素；`scripts/_correspondences.py` 就 RWS 国王/骑士 ↔ 黄金黎明 Knight/Prince 的对位并列给出**两种互不相容的学派**（A 按辈分/元素、B 按姿态/图像），不静默择一。16 张「元素中之元素」速查见 `elements-and-numbers.md`。

## 5. Marseille 马赛塔罗的读牌特性

- **数字牌（pip）无叙事图像**：如「宝剑五」只画五把交叠的剑 + 花纹，没有 RWS 那种「捡剑的胜者与败者」场景。故马赛读牌**不能靠图像联想**，而靠：①**数字**数秘义 ②**花色**主题 ③**牌位与邻牌关系（元素尊贵 / 牌阵位置）**。
- 这使马赛更依赖**系统推演**，RWS 更依赖**直觉看图**——是两系最根本的操作差异。
- 元素对应在马赛属**后加**（Etteilla 1790 起），因此宝剑属风或火在马赛传统内**本无定论**（见 `elements-and-numbers.md` §争议）。
- 马赛宫廷四阶为 **Roi–Reine–Cavalier–Valet**（王–后–骑士–侍从），且**正义=8、力量=11**（同马赛传统编号）。

---

## 参考来源

1. A. E. Waite,《The Pictorial Key to the Tarot》(1911) — https://steve-p.org/cards/Rider-Waite-Smith%20divinatory%20meanings.pdf
2. Altar Gods — Thoth Tarot: Understanding the Crowley Tarot Deck（Crowley 改名与 8/11 互换）— https://altargods.com/practical-magic/thoth-tarot/
3. Jack Chanek — A Year of Tarot de Marseille: What Do the Suits Mean? — https://jackofwandstarot.wordpress.com/2023/01/02/a-year-of-tarot-de-marseille-what-do-the-suits-mean/
4. Wikipedia — Rider–Waite Tarot — https://en.wikipedia.org/wiki/Rider%E2%80%93Waite_Tarot
5. Wikipedia — Justice (tarot card)（8/11 编号史）— https://en.wikipedia.org/wiki/Justice_(tarot_card)
6. ⚠ 全文未成功抓取、细节待核实：Wikipedia — Thoth Tarot — https://en.wikipedia.org/wiki/Thoth_Tarot
7. wmjas — Why Waite switched Justice and Strength — https://wmjas.wordpress.com/2014/07/21/why-waite-switched-justice-and-strength/
8. C. LaVielle — The Strength-Justice Tarot Controversy — https://www.clavielle.com/the-strength-justice-tarot-controversy/
9. 3AM Tarot — Strength, Justice, and the Number Eight — https://3amtarot.ghost.io/strength-justice-and-numerology/
10. Tarot Heritage — Turning Points in Tarot History — https://tarot-heritage.com/from-trionfi-to-majorarcana/turning-points-in-tarot-history/
11. 希伯来字母/占星恒定锚点、宫廷学派、Tzaddi 交换：本技能脚本 `scripts/_correspondences.py` 与 `references/correspondences/golden-dawn.md`
12. ⚠ 待核实项：Thoth 各大牌希伯来字母/占星逐张对应（Teth/Lamed/Tzaddi 之外）取自通行黄金黎明常识，建议入库前对照 Crowley《Book of Thoth》、Dummett《The Game of Tarot》再核一手。
