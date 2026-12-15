# 占星与塔罗离线工具

从项目根目录运行以下命令，查看一个合成日期的星盘输出。没有提供出生时刻和地点时，部分结果不可用。

~~~sh
python backend/tools/legacy_astro/natal_chart.py 2003-04-15 --json
python -m pytest -q backend/tools/legacy_astro
~~~

各脚本通过 --help 列出输入参数。用 --json 获取可供其他脚本读取的结构化结果。

| 脚本 | 用途和参考资料 |
| --- | --- |
| natal_chart.py | 按给定日期、时间和坐标计算星盘，见[宫位](../../../knowledge_base/astrology_tarot/astrology/houses.md) |
| aspects.py | 核对[相位和容许度](../../../knowledge_base/astrology_tarot/astrology/aspects.md) |
| dignities.py | 查询[尊贵体系](../../../knowledge_base/astrology_tarot/astrology/dignities.md) |
| transit.py | 使用本命盘与目标日期计算[行运](../../../knowledge_base/astrology_tarot/astrology/transits.md) |
| solar_arc.py | 计算[太阳弧和次限](../../../knowledge_base/astrology_tarot/astrology/progressions-solar-arc.md) |
| synastry.py | 对照两份星盘，见[比较盘和组合盘](../../../knowledge_base/astrology_tarot/astrology/synastry.md) |
| draw_cards.py | 按[牌阵](../../../knowledge_base/astrology_tarot/tarot/spreads.md)和随机种子抽牌 |
| tally.py | 汇总抽牌结果中的[元素与数字](../../../knowledge_base/astrology_tarot/tarot/elements-and-numbers.md) |
| tarot_astro_link.py | 对照[黄金黎明对应表](../../../knowledge_base/astrology_tarot/correspondences/golden-dawn.md)和星盘 |
| geocode.py | 可选的联网地点查询。离线时直接按坐标和时区计算 |

test_astro.py 检查几何和历表，test_tarot.py 检查牌组与对应关系，test_scripts.py 检查命令行错误处理和文档一致性。地名查询测试使用本地模拟响应。未安装可选的 pyswisseph 时，依赖该外部历表的数值对照会被标为跳过。

历表算法来自本仓库的 [PyMeeus 副本](../vendor/NOTICE-pymeeus.md)。文化象征的解释范围见[伦理说明](../../../knowledge_base/astrology_tarot/ethics-and-positioning.md)。
