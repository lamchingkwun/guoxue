"""Read-Only Divination Hub Engine: Meihua Custom Cast (时间/双数/汉字) & 100-Card Book of Classical Answers.

Uses authentic Xiantian Bagua numbers and our vendored almanac hexagram functions so
every hexagram (本卦/互卦/变卦), Yao line array, and Ti-Yong verdict is 100% deterministic.
The Book of Classical Answers («国学百签») encompasses all 64 hexagrams of «周易» plus
36 curated aphorisms from classical Chinese philosophy and fate classics (100 cards total).
"""

from __future__ import annotations

import hashlib
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_zhanshi")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lunar_python import Solar  # type: ignore[import-not-found]
import almanac as _legacy_almanac  # type: ignore[import-not-found]

_c = _legacy_almanac.C

# 100 Authentic Classical Chinese Oracle Cards:
#   #1–#64 : Complete 64 Hexagrams of 《周易》 in canonical King Wen order
#   #65–#100: 36 Curated Classics (《道德经》《论语》《中庸》《庄子》《菜根谭》及命理四书等)
ORACLE_CARDS: list[dict[str, str]] = [
    # ── 一至六十四签：《周易》六十四卦全签 ──
    {"quote": "天行健，君子以自强不息。", "source": "《周易·乾卦》", "category": "周易六十四卦", "grade": "上上", "theme": "笃行开创", "hint": "时机已在手中，不必再徘徊观望，以持续行动破局。"},
    {"quote": "地势坤，君子以厚德载物。", "source": "《周易·坤卦》", "category": "周易六十四卦", "grade": "上上", "theme": "厚积承托", "hint": "先稳住根基与口碑，包容协作比单点冲刺更见长效。"},
    {"quote": "云雷屯，君子以经纶。", "source": "《周易·屯卦》", "category": "周易六十四卦", "grade": "蓄势", "theme": "初创理顺", "hint": "万事开头略显繁杂，拆清步骤逐一理顺，渐见晴朗。"},
    {"quote": "山下出泉，蒙；君子以果行育德。", "source": "《周易·蒙卦》", "category": "周易六十四卦", "grade": "中平", "theme": "虚心问学", "hint": "眼前尚有信息盲区，先补足认知与调研，再做定夺。"},
    {"quote": "云上于天，需；君子以饮食宴乐。", "source": "《周易·需卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "静待成熟", "hint": "火候尚差一步，保持从容与耐心，急推反易失准。"},
    {"quote": "天与水违行，讼；君子以作事谋始。", "source": "《周易·讼卦》", "category": "周易六十四卦", "grade": "慎行", "theme": "明晰契约", "hint": "防微杜渐、把规则与预期写在前面，远胜事后争执。"},
    {"quote": "地中有水，师；君子以容民畜众。", "source": "《周易·师卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "统筹纪律", "hint": "明确唯一主目标与纪律节奏，方能整合众人之力。"},
    {"quote": "地上有水，比；先王以建万国，亲诸侯。", "source": "《周易·比卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "择善结盟", "hint": "主动与志同道合者建立互信联盟，独行快而众行远。"},
    {"quote": "风行天上，小畜；君子以懿文德。", "source": "《周易·小畜卦》", "category": "周易六十四卦", "grade": "中平", "theme": "小步蓄势", "hint": "大局未开前先精进专业与表达，点滴积累皆为伏笔。"},
    {"quote": "履虎尾，不咥人，亨。", "source": "《周易·履卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "审慎守礼", "hint": "虽有压力与挑战，守住分寸与专业礼节即可平安穿越。"},
    {"quote": "天地交，泰；后以财成天地之道。", "source": "《周易·泰卦》", "category": "周易六十四卦", "grade": "上上", "theme": "顺势通达", "hint": "上下沟通顺畅，正是趁势推进关键合作与计划的佳期。"},
    {"quote": "天地不交，否；君子以俭德辟难。", "source": "《周易·否卦》", "category": "周易六十四卦", "grade": "蓄势", "theme": "收敛蓄力", "hint": "外部环境暂显闭塞，切忌硬撞，修内功、守底线待转机。"},
    {"quote": "天与火，同人；君子以类族辨物。", "source": "《周易·同人卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "同频共振", "hint": "跳出狭隘小圈子，去更大舞台寻找真正同频的伙伴。"},
    {"quote": "火在天上，大有；君子以遏恶扬善，顺天休命。", "source": "《周易·大有卦》", "category": "周易六十四卦", "grade": "上上", "theme": "丰盛光明", "hint": "资源与声望渐入佳境，越在顺境越要宽厚自律、分享成果。"},
    {"quote": "地山谦，君子以裒多益寡，称物平施。", "source": "《周易·谦卦》", "category": "周易六十四卦", "grade": "上上", "theme": "谦逊致远", "hint": "低调务实、让利共赢，看似退一步实则赢得最大助力。"},
    {"quote": "雷出地奋，豫；先王以作乐崇德。", "source": "《周易·豫卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "顺心悦行", "hint": "顺应热情与众望主动出击，但记得在欢欣中保留备选预案。"},
    {"quote": "泽中有雷，随；君子以向晦入宴息。", "source": "《周易·随卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "随时调频", "hint": "不必死守旧方案，顺应环境节奏该动则动、该歇则歇。"},
    {"quote": "山下有风，蛊；君子以振民育德。", "source": "《周易·蛊卦》", "category": "周易六十四卦", "grade": "蓄势", "theme": "除弊焕新", "hint": "积压已久的小毛病宜趁早彻底清理，敢破旧方能立新。"},
    {"quote": "泽上有地，临；君子以教思无穷，容保民无疆。", "source": "《周易·临卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "亲临笃进", "hint": "好势头正在靠近，亲自下场把控关键细节比遥控更可靠。"},
    {"quote": "风行地上，观；先王以省方观民设教。", "source": "《周易·观卦》", "category": "周易六十四卦", "grade": "中平", "theme": "静观全貌", "hint": "暂缓急于表态，拉高视角多看两步，局势脉络自会浮现。"},
    {"quote": "雷电噬嗑，先王以明罚敕法。", "source": "《周易·噬嗑卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "果断排障", "hint": "沟通或流程中有梗阻，直面核心矛盾果断咬合疏通即可见效。"},
    {"quote": "山下有火，贲；君子以明庶政，无敢折狱。", "source": "《周易·贲卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "文质兼美", "hint": "适度打磨作品呈现与表达包装，但切记内容扎实重于浮华。"},
    {"quote": "山附于地，剥；上以厚下安宅。", "source": "《周易·剥卦》", "category": "周易六十四卦", "grade": "慎行", "theme": "固本防耗", "hint": "不宜盲目扩张，优先保住现金流、精力与核心阵地，静待周期回暖。"},
    {"quote": "雷在地中，复；先王以至日闭关。", "source": "《周易·复卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "一阳来复", "hint": "低谷已近拐点，新芽初萌时不必急着猛跑，细心呵护即可壮大。"},
    {"quote": "天下雷行，物与无妄。", "source": "《周易·无妄卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "守正无私", "hint": "摒弃侥幸投机之心，回归初心按常识做事，最稳也最快。"},
    {"quote": "天在山中，大畜；君子以多识前言往行，以畜其德。", "source": "《周易·大畜卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "厚积薄发", "hint": "当前正处能力与资源的黄金蓄水期，沉住气，大展拳脚就在后头。"},
    {"quote": "山下有雷，颐；君子以慎言语，节饮食。", "source": "《周易·颐卦》", "category": "周易六十四卦", "grade": "中平", "theme": "涵养身心", "hint": "留心嘴上分寸与身体节律，把自己照顾好就是最强的竞争力。"},
    {"quote": "泽灭木，大过；君子以独立不惧，遁世无闷。", "source": "《周易·大过卦》", "category": "周易六十四卦", "grade": "蓄势", "theme": "担当破局", "hint": "事态超常需非常之法，扛住独行压力、稳住中梁则可反败为胜。"},
    {"quote": "水洊至，习坎；君子以常德行，习教事。", "source": "《周易·坎卦》", "category": "周易六十四卦", "grade": "慎行", "theme": "涉险守恒", "hint": "接连遇到考验切勿慌乱，像流水般保持恒心与节奏便能出谷入海。"},
    {"quote": "明两作，离；大人以继明照于四方。", "source": "《周易·离卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "明察借势", "hint": "看清依附的平台与自身专长，持续发光发热自会吸引贵人照见。"},
    {"quote": "山上有泽，咸；君子以虚受人。", "source": "《周易·咸卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "虚心感应", "hint": "放下预设与防备去倾听对方，真诚共鸣将打开关系与合作新局。"},
    {"quote": "雷风恒，君子以立不易方。", "source": "《周易·恒卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "久久为功", "hint": "方向既已看准便不必左右摇摆，把正确的动作重复到量变生质变。"},
    {"quote": "天下有山，遁；君子以远小人，不恶而严。", "source": "《周易·遁卦》", "category": "周易六十四卦", "grade": "中平", "theme": "知机善退", "hint": "避开消耗你的无意义拉扯并非退缩，而是为下一场关键战保存实力。"},
    {"quote": "雷在天上，大壮；君子以非礼弗履。", "source": "《周易·大壮卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "刚而有节", "hint": "势头强盛时更要守住边界与分寸，忌逞一时之勇而触藩受阻。"},
    {"quote": "明出地上，晋；君子以自昭明德。", "source": "《周易·晋卦》", "category": "周易六十四卦", "grade": "上上", "theme": "旭日东升", "hint": "能见度与上升通道同步开启，大方展示阶段成果易获赏识提拔。"},
    {"quote": "明入地中，明夷；君子以莅众，用晦而明。", "source": "《周易·明夷卦》", "category": "周易六十四卦", "grade": "蓄势", "theme": "韬光养晦", "hint": "环境暂不利高调露锋芒，外示平和、内心雪亮，保全智慧静待天明。"},
    {"quote": "风自火出，家人；君子以言有物而行有恒。", "source": "《周易·家人卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "齐家安内", "hint": "先理顺身边最亲近的人际与内部协作，后院安稳则外事自顺。"},
    {"quote": "上火下泽，睽；君子以同而异。", "source": "《周易·睽卦》", "category": "周易六十四卦", "grade": "中平", "theme": "求同存异", "hint": "观点分歧不必强求完全一致，先从彼此共识的小事合作破冰。"},
    {"quote": "山上有水，蹇；君子以反身修德。", "source": "《周易·蹇卦》", "category": "周易六十四卦", "grade": "慎行", "theme": "遇阻反求", "hint": "前方一时难行不妨停步自省并寻求外援，换条路径反而更省力。"},
    {"quote": "雷雨作，解；君子以赦过宥罪。", "source": "《周易·解卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "冰雪消融", "hint": "紧绷局面正在松动化解，宜顺势放下旧怨、抓紧落袋核心目标。"},
    {"quote": "山下有泽，损；君子以惩忿窒欲。", "source": "《周易·损卦》", "category": "周易六十四卦", "grade": "中平", "theme": "舍末取本", "hint": "果断舍弃消耗精力的次要枝节，做减法正是为了真正的增益。"},
    {"quote": "风雷益，君子以见善则迁，有过则改。", "source": "《周易·益卦》", "category": "周易六十四卦", "grade": "上上", "theme": "敏捷增益", "hint": "果断吸收良性反馈并快速迭代，当前投入的回报率极高。"},
    {"quote": "泽上于天，夬；君子以施禄及下，居德则忌。", "source": "《周易·夬卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "明断决绝", "hint": "该拍板的事项不宜再拖泥带水，公开透明地做决定并照顾各方利益。"},
    {"quote": "天下有风，姤；后以施命诰四方。", "source": "《周易·姤卦》", "category": "周易六十四卦", "grade": "中平", "theme": "邂逅明辨", "hint": "突如其来的邀约或机遇充满新鲜感，先查清底层契合度再做长承诺。"},
    {"quote": "泽上于地，萃；君子以除戎器，戒不虞。", "source": "《周易·萃卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "聚势防微", "hint": "人气与资源正加速向你汇聚，同时做好风控预案方能把热度沉淀为资产。"},
    {"quote": "地中生木，升；君子以顺德，积小以高大。", "source": "《周易·升卦》", "category": "周易六十四卦", "grade": "上上", "theme": "稳步攀升", "hint": "如幼木破土节节拔高，不求一夜暴富，扎扎实实每一步都在增值。"},
    {"quote": "泽无水，困；君子以致命遂志。", "source": "《周易·困卦》", "category": "周易六十四卦", "grade": "蓄势", "theme": "守志待通", "hint": "泽里没有水，比喻条件受限。守志指的是在受限时仍抓住最重要的事，把力气用在能改变的地方。"},
    {"quote": "木上有水，井；君子以劳民劝相。", "source": "《周易·井卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "源远流长", "hint": "像古井一样持续输出稳定价值，把服务或作品做到可复用便自带护城河。"},
    {"quote": "泽中有火，革；君子以治历明时。", "source": "《周易·革卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "顺时革新", "hint": "旧方法已到边界，选准清晰节点有序求变，必能焕发全新生机。"},
    {"quote": "木上有火，鼎；君子以正位凝命。", "source": "《周易·鼎卦》", "category": "周易六十四卦", "grade": "上上", "theme": "立新成器", "hint": "经过充分沉淀，已具备确立新标准与稳固长远成果的底气。"},
    {"quote": "洊雷震，君子以恐惧修省。", "source": "《周易·震卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "闻变不惊", "hint": "突发消息看似惊心，其实是一记提醒；稳住阵脚、迅速复盘反成转机。"},
    {"quote": "兼山，艮；君子以思不出其位。", "source": "《周易·艮卦》", "category": "周易六十四卦", "grade": "中平", "theme": "适时止观", "hint": "行所当行、止所当止，先关掉外界噪音，看清自己当下真正站位。"},
    {"quote": "山上有木，渐；君子以居贤德善俗。", "source": "《周易·渐卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "循序渐进", "hint": "不可贪捷径求一步到位，按部就班推进终得最稳固的正果。"},
    {"quote": "泽上有雷，归妹；君子以永终知敝。", "source": "《周易·归妹卦》", "category": "周易六十四卦", "grade": "慎行", "theme": "虑远明终", "hint": "不要只因一时冲动或眼前甜头匆忙入局，先想清长期权责与退路。"},
    {"quote": "雷电皆至，丰；君子以折狱致刑。", "source": "《周易·丰卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "盛大当机", "hint": "眼下正处能量高点，趁势把最难的核心任务拿下，同时居盛思变。"},
    {"quote": "山上有火，旅；君子以明慎用刑而不留狱。", "source": "《周易·旅卦》", "category": "周易六十四卦", "grade": "中平", "theme": "客中守柔", "hint": "身处陌生环境或变动期，保持谦和灵活、轻装快决最易顺遂。"},
    {"quote": "随风巽，君子以申命行事。", "source": "《周易·巽卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "柔顺渗透", "hint": "硬推不如细风浸润，通过反复沟通与温和协作，阻力自会消融。"},
    {"quote": "丽泽兑，君子以朋友讲习。", "source": "《周易·兑卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "和悦切磋", "hint": "多与良师益友切磋交流，轻松愉悦的氛围里往往藏着关键灵感。"},
    {"quote": "风行水上，涣；先王以享于帝立庙。", "source": "《周易·涣卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "散结凝聚", "hint": "旧的心结或僵局正在吹散，及时树立清晰共同目标便能重聚人心。"},
    {"quote": "泽上有水，节；君子以制数度，议德行。", "source": "《周易·节卦》", "category": "周易六十四卦", "grade": "中吉", "theme": "适度有节", "hint": "建立可持续的作息、预算与节奏，过松散漫、过紧易折，甘节最宜。"},
    {"quote": "泽上有风，中孚；君子以议狱缓死。", "source": "《周易·中孚卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "以诚相感", "hint": "放下多余算计，用坦诚和信义沟通最能打动人心、打开局面。"},
    {"quote": "山上有雷，小过；君子以行过乎恭，丧过乎哀，用过乎俭。", "source": "《周易·小过卦》", "category": "周易六十四卦", "grade": "中平", "theme": "精微稳行", "hint": "眼下适合做精细小事、不宜冒进大举；态度更谦、开支更省即占先机。"},
    {"quote": "水在火上，既济；君子以思患而豫防之。", "source": "《周易·既济卦》", "category": "周易六十四卦", "grade": "上吉", "theme": "居安思危", "hint": "阶段目标已近圆满，恰须留心收尾细节与后续长远护城河。"},
    {"quote": "火在水上，未济；君子以慎辨物居方。", "source": "《周易·未济卦》", "category": "周易六十四卦", "grade": "蓄势", "theme": "新篇待启", "hint": "故事尚未写完，审慎辨清各方站位与资源，精彩新章正待展开。"},

    # ── 六十五至一百签：诸子经典与传统命理名句（36 签）──
    {"quote": "上善若水。水善利万物而不争。", "source": "《道德经·第八章》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "柔韧致胜", "hint": "不逞口舌意气之争，像流水般贴合现实地形前进，终能穿石入海。"},
    {"quote": "致虚极，守静笃。万物并作，吾以观复。", "source": "《道德经·第十六章》", "category": "诸子与命理典籍", "grade": "中平", "theme": "静观周期", "hint": "先让内心从焦虑中静下来，看清事物的往复周期，自然知道何时出手。"},
    {"quote": "合抱之木，生于毫末；九层之台，起于累土。", "source": "《道德经·第六十四章》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "积微成著", "hint": "别低估每天 30 分钟的踏实积累，把眼前这一步做好就已领先大半。"},
    {"quote": "图难于其易，为大于其细。", "source": "《道德经·第六十三章》", "category": "诸子与命理典籍", "grade": "中吉", "theme": "拆解破难", "hint": "再棘手的难题，拆成今天就能做完的三件小事，阻力瞬间减半。"},
    {"quote": "飘风不终朝，骤雨不终日。", "source": "《道德经·第二十三章》", "category": "诸子与命理典籍", "grade": "蓄势", "theme": "风雨有时", "hint": "眼前的波动与情绪风暴都不会长久，不必在暴雨里做影响一生的决定。"},
    {"quote": "知人者智，自知者明；胜人者有力，自胜者强。", "source": "《道德经·第三十三章》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "向内觉醒", "hint": "把注意力从比较他人收回自身，管住自己的节奏与欲望便是真强者。"},
    {"quote": "君子和而不同，小人同而不和。", "source": "《论语·子路》", "category": "诸子与命理典籍", "grade": "中吉", "theme": "独立协作", "hint": "尊重差异而不随波逐流，守住核心原则同时保留温和的表达方式。"},
    {"quote": "无欲速，无见小利。欲速则不达，见小利则大事不成。", "source": "《论语·子路》", "category": "诸子与命理典籍", "grade": "慎行", "theme": "舍近谋远", "hint": "别被短期蝇头小利或焦躁心牵着走，盯紧三年后依然有价值的选择。"},
    {"quote": "人无远虑，必有近忧。", "source": "《论语·卫灵公》", "category": "诸子与命理典籍", "grade": "中平", "theme": "未雨绸缪", "hint": "趁现在尚有余力，给关键计划留出 B 方案和资金/时间缓冲垫。"},
    {"quote": "工欲善其事，必先利其器。", "source": "《论语·卫灵公》", "category": "诸子与命理典籍", "grade": "中吉", "theme": "磨刀不误", "hint": "先花时间优化方法、工具或学习框架，磨快刀再砍柴效率倍增。"},
    {"quote": "不患人之不己知，患不知人也。", "source": "《论语·学而》", "category": "诸子与命理典籍", "grade": "中平", "theme": "识人明心", "hint": "不必纠结对方是否立刻懂你，先读懂对方的真实诉求与处境更容易破冰。"},
    {"quote": "知止而后有定，定而后能静，静而后能安，安而后能虑，虑而后能得。", "source": "《礼记·大学》", "category": "诸子与命理典籍", "grade": "上上", "theme": "定静生慧", "hint": "先明确边界与止点，心定了思路自然清澈，好答案往往在安静后浮现。"},
    {"quote": "凡事豫则立，不豫则废。", "source": "《礼记·中庸》", "category": "诸子与命理典籍", "grade": "中吉", "theme": "谋定后动", "hint": "把关键假设、日程和风险提前纸面推演一遍，现场自然从容不迫。"},
    {"quote": "博学之，审问之，慎思之，明辨之，笃行之。", "source": "《礼记·中庸》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "知行闭环", "hint": "既不要盲干也不要空想，调研—思考—验证—落地跑完一轮就豁然开朗。"},
    {"quote": "行有不得者，皆反求诸己。", "source": "《孟子·离娄上》", "category": "诸子与命理典籍", "grade": "蓄势", "theme": "反求诸己", "hint": "对外抱怨换不来控制权，从自己可控的一厘米开始调整，局面立刻改观。"},
    {"quote": "虽有智慧，不如乘势；虽有镃基，不如待时。", "source": "《孟子·公孙丑上》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "顺势待时", "hint": "个人努力与时代/周期共振最省力，看准风向再全力加码。"},
    {"quote": "得道者多助，失道者寡助。", "source": "《孟子·公孙丑下》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "立心公道", "hint": "做一个能让合作方也获益的方案，贵人与口碑会自己找上门来。"},
    {"quote": "且夫水之积也不厚，则其负大舟也无力。", "source": "《庄子·逍遥游》", "category": "诸子与命理典籍", "grade": "蓄势", "theme": "厚水负舟", "hint": "如果觉得承载不住更大的机会，正好趁当下把专业水位再垫高一层。"},
    {"quote": "批大郤，导大窾，因其固然。", "source": "《庄子·养生主》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "顺理游刃", "hint": "别在最硬的骨头上硬砍，找准系统缝隙与杠杆点，四两可拨千斤。"},
    {"quote": "物物而不物于物，则胡可得而累邪！", "source": "《庄子·山木》", "category": "诸子与命理典籍", "grade": "中平", "theme": "驾驭外物", "hint": "工具、金钱、评价都应为你服务；别让身外数字反过来绑架你的快乐。"},
    {"quote": "昔之善战者，先为不可胜，以待敌之可胜。", "source": "《孙子兵法·军形篇》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "先守不败", "hint": "先堵住自己的漏洞立于不败之地，机会窗口自然会向准备最充分的人敞开。"},
    {"quote": "激水之疾，至于漂石者，势也。", "source": "《孙子兵法·兵势篇》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "造势借力", "hint": "单打独斗太费劲时，思考如何借平台、借工具、借节奏形成势能。"},
    {"quote": "风来疏竹，风过而竹不留声；雁度寒潭，雁去而潭不留影。", "source": "《菜根谭》", "category": "诸子与命理典籍", "grade": "中平", "theme": "事过心清", "hint": "事情来了全心应对，过去便干脆翻篇，不要替昨天的情绪反复买单。"},
    {"quote": "路径窄处，留一步与人行；滋味浓的，减三分让人尝。", "source": "《菜根谭》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "留有余地", "hint": "说话做事留三分余地、利益分配让三分温情，长远看都是给自己铺路。"},
    {"quote": "伏久者飞必高，开先者谢独早。", "source": "《菜根谭》", "category": "诸子与命理典籍", "grade": "蓄势", "theme": "大器晚成", "hint": "不必羡慕别人一时抢跑，扎根越深、沉潜越久，起飞后的高度越稳健。"},
    {"quote": "从前种种，譬如昨日死；从后种种，譬如今日生。", "source": "《了凡四训·立命之学》", "category": "诸子与命理典籍", "grade": "上上", "theme": "今日重启", "hint": "过往遗憾不能定义未来，从今天这一念、这一步开始，命运即可改写。"},
    {"quote": "务实则基固，谦卑则福聚，改过则运新。", "source": "《了凡四训·改过之法》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "修心改运", "hint": "挑出一个反复绊倒自己的小习惯认真改掉，往往比求任何捷径都灵验。"},
    {"quote": "物来顺应，未来不迎，当时不杂，既过不恋。", "source": "《曾国藩家书》", "category": "诸子与命理典籍", "grade": "上上", "theme": "专注当下", "hint": "别为未发生的担忧耗尽心力，把注意力百分之百收回到眼前这一件事。"},
    {"quote": "结硬寨，打呆仗，步步为营，久必见功。", "source": "《曾国藩家书》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "稳扎稳打", "hint": "少迷信花哨奇招，用最扎实的基本功把每个环节做牢，对手自会失误。"},
    {"quote": "论命首重调候，寒则暖之，燥则润之。", "source": "《穷通宝典》", "category": "诸子与命理典籍", "grade": "中吉", "theme": "因时调和", "hint": "眼下不必硬碰强推，先补足局势最缺的那一味「调候」要素：急则缓之，冷则暖之。"},
    {"quote": "有病方为贵，无伤不是奇；格中如去病，财禄两相随。", "source": "《神峰通考》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "直面破题", "hint": "让你最不安的那个卡点，恰恰是解开整盘局面的关键钥匙，解决它即跃升。"},
    {"quote": "旺极宜泄不宜克，衰极宜扶不宜帮。", "source": "《滴天髓》", "category": "诸子与命理典籍", "grade": "中吉", "theme": "顺势疏导", "hint": "面对汹涌情绪或强势阻力，疏导转化与给出口永远胜过正面硬压。"},
    {"quote": "清纯为贵，杂浊为次；删繁就简，主线自明。", "source": "《子平真诠》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "聚焦纯粹", "hint": "砍掉模棱两可的备选项，把全部筹码集中在一件最确定的核心主线上。"},
    {"quote": "阴阳和谐，五行中和，偏枯虽一时得势亦难长久。", "source": "《三命通会》", "category": "诸子与命理典籍", "grade": "中平", "theme": "中和持久", "hint": "平衡事业与生活、进取与休养，走得稳、走得远远胜过短期透支爆发。"},
    {"quote": "法于阴阳，和于术数，食饮有节，起居有常。", "source": "《黄帝内经·素问》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "顺时养生", "hint": "答案有时不在焦虑的脑海里，好好睡一觉、晒晒太阳，能量回来直觉就准了。"},
    {"quote": "恬淡虚无，真气从之；精神内守，病安从来。", "source": "《黄帝内经·素问》", "category": "诸子与命理典籍", "grade": "上吉", "theme": "精神内守", "hint": "把向外散逸的注意力收拢回内心，心神不乱，外界风浪便伤不了你。"},
]


def _hour_zhi_num(hour: int) -> int:
    """Traditional 1..12 Earthly Branch index for hour (子=1 .. 亥=12)."""
    return ((hour + 1) // 2) % 12 + 1


def resolve_meihua(upper: str, lower: str, moving: int) -> dict[str, Any]:
    """Reconstruct a completed cast without consulting the clock or drawing again."""
    if upper not in _c.TRIGRAM_WUXING or lower not in _c.TRIGRAM_WUXING or not 1 <= moving <= 6:
        raise ValueError("卦象或动爻无效")
    lines = _c.hexagram_lines(upper, lower)
    bian = _legacy_almanac._bian_gua(lines, moving)
    return {
        "ben_gua": _c.hexagram_of(upper, lower),
        "hu_gua": _legacy_almanac._hu_gua(lines),
        "bian_gua": bian,
        "moving_yao": moving,
        "ti_yong": _legacy_almanac._ti_yong(upper, lower, moving, bian),
    }


def cast_meihua_custom(
    *,
    mode: str = "time",
    num_a: int | None = None,
    num_b: int | None = None,
    text: str | None = None,
    question: str | None = None,
) -> dict[str, Any]:
    """Cast a deterministic Meihua Yishu hexagram via time, dual numbers, or Chinese text."""
    now = datetime.now()
    lunar = Solar.fromYmdHms(now.year, now.month, now.day, now.hour, now.minute, 0).getLunar()

    if mode == "number" and num_a is not None and num_b is not None:
        a = abs(int(num_a)) or 1
        b = abs(int(num_b)) or 1
        t_num = _hour_zhi_num(now.hour)
        upper_n = ((a - 1) % 8) + 1
        lower_n = ((b - 1) % 8) + 1
        moving = ((a + b + t_num - 1) % 6) + 1
        method_label = f"双数起卦法（上数 {a}、下数 {b} + 时支数 {t_num}）"
    elif mode == "text" and (text or "").strip():
        cleaned = "".join(ch for ch in (text or "").strip() if not ch.isspace())
        mid = max(1, len(cleaned) // 2)
        left_part = cleaned[:mid]
        right_part = cleaned[mid:] or cleaned
        a = sum(ord(ch) for ch in left_part)
        b = sum(ord(ch) for ch in right_part)
        t_num = _hour_zhi_num(now.hour)
        upper_n = ((a - 1) % 8) + 1
        lower_n = ((b - 1) % 8) + 1
        moving = ((a + b + t_num - 1) % 6) + 1
        method_label = f"心念文字起卦法（「{cleaned[:12]}」+ 时支数 {t_num}）"
    else:
        cast_raw = _legacy_almanac._meihua_cast(lunar, now.hour)
        upper_name = cast_raw["upper_trigram"]["name"]
        lower_name = cast_raw["lower_trigram"]["name"]
        ben_lines = list(_c.hexagram_lines(upper_name, lower_name))
        hu_lines = list(_c.hexagram_lines(cast_raw["hu_gua"]["upper"], cast_raw["hu_gua"]["lower"]))
        bian_lines = list(_c.hexagram_lines(cast_raw["bian_gua"]["upper"], cast_raw["bian_gua"]["lower"]))
        return {
            **cast_raw,
            "mode": "time",
            "question": (question or "").strip(),
            "cast_time": now.strftime("%Y-%m-%d %H:%M"),
            "ben_lines": ben_lines,
            "hu_lines": hu_lines,
            "bian_lines": bian_lines,
        }

    upper = _c.XIANTIAN_NUM_TO_TRIGRAM[upper_n]
    lower = _c.XIANTIAN_NUM_TO_TRIGRAM[lower_n]
    cast = resolve_meihua(upper, lower, moving)
    hu, bian = cast["hu_gua"], cast["bian_gua"]

    return {
        "mode": mode,
        "method": method_label,
        "question": (question or "").strip(),
        "cast_time": now.strftime("%Y-%m-%d %H:%M"),
        "upper_trigram": {"name": upper, "num": upper_n, "wuxing": _c.TRIGRAM_WUXING[upper]},
        "lower_trigram": {"name": lower, "num": lower_n, "wuxing": _c.TRIGRAM_WUXING[lower]},
        **cast,
        "moving_in": "下卦(内)" if moving <= 3 else "上卦(外)",
        "ben_lines": list(_c.hexagram_lines(upper, lower)),
        "hu_lines": list(_c.hexagram_lines(hu["upper"], hu["lower"])),
        "bian_lines": list(_c.hexagram_lines(bian["upper"], bian["lower"])),
    }


def draw_oracle_answer(
    *,
    question: str | None = None,
    seed: int | None = None,
    exclude_no: int | None = None,
) -> dict[str, Any]:
    """Draw one classical reflection card from the 100-card 'Book of Classical Answers'."""
    total = len(ORACLE_CARDS)
    if seed is not None:
        idx = abs(int(seed)) % total
    else:
        q = (question or "").strip()
        entropy = f"{q}|{datetime.now().isoformat()}|{random.randint(0, 9999999)}"
        idx = int(hashlib.sha256(entropy.encode("utf-8")).hexdigest()[:8], 16) % total
        if exclude_no is not None and total > 1 and (idx + 1) == exclude_no:
            idx = (idx + random.randint(1, total - 1)) % total
    card = ORACLE_CARDS[idx]
    return {
        "card_no": idx + 1,
        "total_cards": total,
        "question": (question or "").strip(),
        "drawn_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        **card,
    }
